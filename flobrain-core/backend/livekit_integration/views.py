from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from livekit import api

from users.views import get_user_from_request
from chat.models import ChatRoom
from calendar_app.models import CalendarEvent, MeetingAttendee

from .models import CallSession


class LiveKitTokenView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        user = get_user_from_request(request)

        if not user:
            return Response(
                {"detail": "Authentication required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        chat_room_id = request.data.get("chat_room_id")
        event_id = request.data.get("calendar_event_id")

        # Exactly one resource must be provided.
        if bool(chat_room_id) == bool(event_id):
            return Response(
                {
                    "detail": (
                        "Provide exactly one of chat_room_id "
                        "or calendar_event_id."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        chat_room = None
        event = None

        # Validate chat room membership.
        if chat_room_id:
            chat_room = ChatRoom.objects.filter(
                id=chat_room_id,
                room_members__user=user,
            ).first()

            if not chat_room:
                return Response(
                    {"detail": "Chat room not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            room_name = f"flobrain-chat-{chat_room.id}"

        # Validate calendar meeting ownership or invitation.
        else:
            event = (
                CalendarEvent.objects.filter(
                    id=event_id,
                    event_type=CalendarEvent.TYPE_MEETING,
                )
                .filter(
                    models.Q(owner=user)
                    | models.Q(attendees__user=user)
                )
                .exclude(
                    attendees__user=user,
                    attendees__response_status=MeetingAttendee.DECLINED,
                )
                .distinct()
                .first()
            )

            if not event:
                return Response(
                    {"detail": "Meeting not found or access denied."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            room_name = f"flobrain-meeting-{event.id}"

        # Verify LiveKit configuration.
        if not all(
            [
                settings.LIVEKIT_URL,
                settings.LIVEKIT_API_KEY,
                settings.LIVEKIT_API_SECRET,
            ]
        ):
            return Response(
                {"detail": "LiveKit is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Generate a short-lived token with room-specific permissions.
        token = (
            api.AccessToken(
                settings.LIVEKIT_API_KEY,
                settings.LIVEKIT_API_SECRET,
            )
            .with_identity(str(user.id))
            .with_name(getattr(user, "username", "") or user.email)
            .with_ttl(timedelta(minutes=15))
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .to_jwt()
        )

        # Create or reuse the active call session.
        CallSession.objects.get_or_create(
            room_name=room_name,
            status=CallSession.STATUS_ACTIVE,
            defaults={
                "chat_room": chat_room,
                "calendar_event": event,
                "created_by": user,
            },
        )

        return Response(
            {
                "token": token,
                "url": settings.LIVEKIT_URL,
                "room": room_name,
            },
            status=status.HTTP_200_OK,
        )


class LiveKitWebhookView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        # Verify LiveKit configuration.
        if not settings.LIVEKIT_API_KEY or not settings.LIVEKIT_API_SECRET:
            return Response(
                {"detail": "LiveKit is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Validate the webhook signature.
        try:
            receiver = api.WebhookReceiver(
                api.TokenVerifier(
                    settings.LIVEKIT_API_KEY,
                    settings.LIVEKIT_API_SECRET,
                )
            )

            event = receiver.receive(
                request.body.decode("utf-8"),
                request.headers.get("Authorization", ""),
            )

        except Exception:
            return Response(
                {"detail": "Invalid webhook signature."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        room_name = getattr(
            getattr(event, "room", None),
            "name",
            "",
        )
        event_type = event.event

        if not room_name:
            return Response(
                {"detail": "Webhook room is missing."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Handle room started.
        if event_type == "room_started":
            session, _ = CallSession.objects.get_or_create(
                room_name=room_name,
                status=CallSession.STATUS_ACTIVE,
                defaults={
                    "started_at": timezone.now(),
                },
            )

            # A session may already exist because a token was requested.
            if not session.started_at:
                session.started_at = timezone.now()
                session.save(
                    update_fields=[
                        "started_at",
                        "updated_at",
                    ]
                )

        # Handle room finished.
        elif event_type == "room_finished":
            CallSession.objects.filter(
                room_name=room_name,
                status=CallSession.STATUS_ACTIVE,
            ).update(
                status=CallSession.STATUS_ENDED,
                ended_at=timezone.now(),
            )

        # Handle participant joined or left.
        elif event_type in (
            "participant_joined",
            "participant_left",
        ):
            session = CallSession.objects.filter(
                room_name=room_name,
                status=CallSession.STATUS_ACTIVE,
            ).first()

            if session:
                identity = getattr(
                    getattr(event, "participant", None),
                    "identity",
                    "",
                )

                # Preserve the history of everyone who joined.
                # Do not remove identities when participants leave.
                if identity and event_type == "participant_joined":
                    participants = list(session.participants or [])

                    if identity not in participants:
                        participants.append(identity)
                        session.participants = participants
                        session.save(
                            update_fields=[
                                "participants",
                                "updated_at",
                            ]
                        )

        # Handle recording completion.
        elif event_type == "egress_ended":
            session = (
                CallSession.objects.filter(
                    room_name=room_name,
                )
                .order_by("-created_at")
                .first()
            )

            if session:
                session.recording_completed = True
                session.recording_id = getattr(
                    getattr(event, "egress_info", None),
                    "egress_id",
                    "",
                )

                session.save(
                    update_fields=[
                        "recording_completed",
                        "recording_id",
                        "updated_at",
                    ]
                )

        return Response(
            {"detail": "Webhook received."},
            status=status.HTTP_200_OK,
        )