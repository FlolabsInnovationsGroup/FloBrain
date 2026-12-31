from zoneinfo import ZoneInfoNotFoundError

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_app.models import MeetingAttendee
from calendar_app.recurrence import RecurrenceError
from chat.events import broadcast_message
from chat.models import ChatRoom, ChatRoomMember, Message
from chat.messaging import MessageRejected, clean_message_input
from flobrain.api_support import not_found, unauthorized
from users.display import public_name

from .views import (
    _bad_fields,
    _match_occurrence,
    _parse_occurrence,
    _user,
    _visible_meeting,
)


MAX_MESSAGE_LENGTH = 2000
MAX_MESSAGES_PER_MINUTE = 20

ALLOWED_QUERY_FIELDS = {
    "at",
    "channel",
    "with",
    "cursor",
    "limit",
}

ALLOWED_BODY_FIELDS = {
    "occurrence_start",
    "channel",
    "text",
    "to_user_id",
}


# ---------------------------------------------------------------------
# OpenAPI serializers
# ---------------------------------------------------------------------


class MeetingChatSenderSerializer(serializers.Serializer):
    id = serializers.CharField(allow_null=True)
    name = serializers.CharField()


class MeetingChatMessageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    sender = MeetingChatSenderSerializer()
    text = serializers.CharField()
    sent_at = serializers.DateTimeField()


class MeetingChatListSerializer(serializers.Serializer):
    room_id = serializers.IntegerField()
    results = MeetingChatMessageSerializer(many=True)
    next_cursor = serializers.CharField(allow_null=True)


class MeetingChatCreateSerializer(serializers.Serializer):
    occurrence_start = serializers.DateTimeField()
    channel = serializers.ChoiceField(
        choices=["group", "personal"],
    )
    text = serializers.CharField(max_length=MAX_MESSAGE_LENGTH)
    to_user_id = serializers.CharField(required=False, allow_blank=False)


class MeetingChatCreateResponseSerializer(serializers.Serializer):
    room_id = serializers.IntegerField()
    id = serializers.IntegerField()
    sender = MeetingChatSenderSerializer()
    text = serializers.CharField()
    sent_at = serializers.DateTimeField()


# ---------------------------------------------------------------------
# Meeting authorization
# ---------------------------------------------------------------------


def _chat_meeting(meeting_id, user):
    """
    Only the host and non-declined invitees can use meeting chat.

    Team membership alone does not grant access to meeting chat.
    """
    event = _visible_meeting(meeting_id, user)

    if event is None:
        return None

    if event.owner_id == user.id:
        return event

    invited = MeetingAttendee.objects.filter(
        event=event,
        user=user,
    ).exclude(
        response_status=MeetingAttendee.DECLINED,
    ).exists()

    return event if invited else None


def _resolve_chat_context(meeting_id, user, raw_at):
    """Resolve and validate a specific meeting occurrence."""
    if not raw_at:
        return None, None, _bad_fields("at is required")

    at = _parse_occurrence(raw_at)

    if not at:
        return None, None, _bad_fields(
            "at must be a timezone-aware ISO datetime"
        )

    event = _chat_meeting(meeting_id, user)

    if event is None:
        return None, None, not_found()

    try:
        match = _match_occurrence(event, at)
    except (
        RecurrenceError,
        ValueError,
        ZoneInfoNotFoundError,
    ):
        return None, None, _bad_fields(
            "Invalid meeting recurrence or timezone"
        )

    if not match:
        return None, None, not_found()

    return event, match[0], None


# ---------------------------------------------------------------------
# Meeting chat room
# ---------------------------------------------------------------------


def _get_meeting_room(event, occurrence_start):
    """
    Get one persistent ChatRoom per meeting occurrence.

    Reuses existing ChatRoom and ChatRoomMember models.
    Only the host and active invitees become chat-room members.
    """
    with transaction.atomic():
        room, _created = ChatRoom.objects.get_or_create(
            meeting_event=event,
            occurrence_start=occurrence_start,
            defaults={
                "title": event.title[:255],
                "created_by_id": event.owner_id,
                "kind": ChatRoom.KIND_GROUP,
            },
        )

        participants = {
            attendee.user_id: ChatRoomMember.ROLE_MEMBER
            for attendee in event.attendees.exclude(
                response_status=MeetingAttendee.DECLINED
            )
        }

        participants[event.owner_id] = ChatRoomMember.ROLE_ADMIN

        # Remove people who are no longer authorized.
        removed_ids = list(
            ChatRoomMember.objects.filter(
                room=room,
            ).exclude(
                user_id__in=participants.keys(),
            ).values_list("user_id", flat=True)
        )

        ChatRoomMember.objects.filter(
            room=room,
            user_id__in=removed_ids,
        ).delete()

        # Ensure all current participants are members.
        existing_ids = set(
            ChatRoomMember.objects.filter(
                room=room,
                user_id__in=participants.keys(),
            ).values_list("user_id", flat=True)
        )

        ChatRoomMember.objects.bulk_create(
            [
                ChatRoomMember(
                    room=room,
                    user_id=user_id,
                    role=role,
                )
                for user_id, role in participants.items()
                if user_id not in existing_ids
            ],
            ignore_conflicts=True,
        )

        ChatRoomMember.objects.filter(
            room=room,
            user_id=event.owner_id,
        ).update(
            role=ChatRoomMember.ROLE_ADMIN
        )

    return room


# ---------------------------------------------------------------------
# Personal message recipient
# ---------------------------------------------------------------------


def _find_recipient(event, recipient_id):
    """
    A personal-message recipient must be the host
    or a non-declined invitee.
    """
    if not recipient_id:
        return None

    if str(event.owner_id) == str(recipient_id):
        return event.owner

    try:
        attendee = (
            MeetingAttendee.objects.select_related("user")
            .filter(
                event=event,
                user_id=recipient_id,
            )
            .exclude(
                response_status=MeetingAttendee.DECLINED
            )
            .first()
        )
    except (
        ValueError,
        TypeError,
        ValidationError,
    ):
        return None

    return attendee.user if attendee else None


# ---------------------------------------------------------------------
# Message serialization
# ---------------------------------------------------------------------


def _serialize_message(message):
    sender = message.sender

    return {
        "id": message.id,
        "sender": {
            "id": str(sender.id) if sender else None,
            "name": (
                public_name(sender)
                if sender
                else "Deleted user"
            ),
        },
        "text": message.content,
        "sent_at": message.created_at.isoformat(),
    }


# ---------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------


def _rate_limited(user):
    """Allow at most 20 meeting-chat messages per user per minute."""
    bucket = int(timezone.now().timestamp() // 60)
    key = f"meeting_chat_rate:{user.id}:{bucket}"

    if cache.add(key, 1, timeout=65):
        return False

    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=65)
        return False

    return count > MAX_MESSAGES_PER_MINUTE


# ---------------------------------------------------------------------
# GET /api/meetings/<id>/chat/
# POST /api/meetings/<id>/chat/
# ---------------------------------------------------------------------


class MeetingChatView(APIView):
    """Read and send messages for one meeting occurrence."""

    @extend_schema(
        summary="List messages for a meeting occurrence",
        description=(
            "Returns group messages or a private conversation. "
            "Only the host and non-declined invitees can access meeting chat. "
            "Personal messages require the with parameter."
        ),
        parameters=[
            OpenApiParameter(
                name="at",
                type=OpenApiTypes.DATETIME,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Timezone-aware occurrence start.",
            ),
            OpenApiParameter(
                name="channel",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=True,
                enum=["group", "personal"],
            ),
            OpenApiParameter(
                name="with",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Other participant's user ID for personal chat.",
            ),
            OpenApiParameter(
                name="cursor",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Message ID cursor.",
            ),
            OpenApiParameter(
                name="limit",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Number of messages. Defaults to 20; maximum 100.",
            ),
        ],
        responses={
            200: MeetingChatListSerializer,
            400: OpenApiResponse(description="Invalid query parameters."),
            401: OpenApiResponse(description="Authentication required."),
            404: OpenApiResponse(description="Meeting not found or inaccessible."),
        },
    )
    def get(self, request, meeting_id):
        user = _user(request)

        if not user:
            return unauthorized()

        unknown = set(request.query_params.keys()) - ALLOWED_QUERY_FIELDS

        if unknown:
            return _bad_fields(
                f"Unknown query parameters: {', '.join(sorted(unknown))}"
            )

        event, occurrence_start, error = _resolve_chat_context(
            meeting_id,
            user,
            request.query_params.get("at"),
        )

        if error:
            return error

        channel = request.query_params.get("channel")

        if channel not in (
            Message.CHANNEL_GROUP,
            Message.CHANNEL_PERSONAL,
        ):
            return _bad_fields(
                "channel must be group or personal"
            )

        raw_limit = request.query_params.get("limit", "20")
        raw_cursor = request.query_params.get("cursor", "0")

        try:
            limit = int(raw_limit)
            cursor = int(raw_cursor)
        except (TypeError, ValueError):
            return _bad_fields(
                "limit and cursor must be integers"
            )

        if not 1 <= limit <= 100:
            return _bad_fields(
                "limit must be between 1 and 100"
            )

        if cursor < 0:
            return _bad_fields(
                "cursor must be zero or greater"
            )

        room = _get_meeting_room(
            event,
            occurrence_start,
        )

        messages = (
            Message.objects.filter(
                room=room,
                channel=channel,
            )
            .select_related("sender")
        )

        if channel == Message.CHANNEL_PERSONAL:
            other_id = request.query_params.get("with")

            if not other_id:
                return _bad_fields(
                    "with is required for personal messages"
                )

            other = _find_recipient(event, other_id)

            if other is None or other.id == user.id:
                return not_found()

            messages = messages.filter(
                (
                    Q(sender=user, recipient=other)
                    | Q(sender=other, recipient=user)
                )
            )

        elif request.query_params.get("with"):
            return _bad_fields(
                "with can only be used with personal messages"
            )

        messages = messages.filter(
            id__gt=cursor,
        ).order_by(
            "created_at",
            "id",
        )

        page = list(messages[:limit + 1])

        has_more = len(page) > limit
        page = page[:limit]

        next_cursor = (
            str(page[-1].id)
            if has_more and page
            else None
        )

        return Response({
            "room_id": room.id,
            "results": [
                _serialize_message(message)
                for message in page
            ],
            "next_cursor": next_cursor,
        })

    @extend_schema(
        summary="Send a group or personal meeting message",
        description=(
            "Saves a plain-text meeting message and broadcasts it through "
            "the existing Channels WebSocket. Personal messages are delivered "
            "only to the sender and recipient. to_user_id is required for "
            "personal messages."
        ),
        request=MeetingChatCreateSerializer,
        responses={
            201: MeetingChatCreateResponseSerializer,
            400: OpenApiResponse(description="Invalid message input."),
            401: OpenApiResponse(description="Authentication required."),
            404: OpenApiResponse(description="Meeting or recipient not found."),
            429: OpenApiResponse(description="Message rate limit exceeded."),
        },
    )
    def post(self, request, meeting_id):
        user = _user(request)

        if not user:
            return unauthorized()

        if not isinstance(request.data, dict):
            return _bad_fields("Expected a JSON object")

        unknown = set(request.data) - ALLOWED_BODY_FIELDS

        if unknown:
            return _bad_fields(
                f"Unknown fields: {', '.join(sorted(unknown))}"
            )

        required = {
            "occurrence_start",
            "channel",
            "text",
        }

        missing = required - set(request.data)

        if missing:
            return _bad_fields(
                f"Missing fields: {', '.join(sorted(missing))}"
            )

        event, occurrence_start, error = _resolve_chat_context(
            meeting_id,
            user,
            request.data.get("occurrence_start"),
        )

        if error:
            return error

        channel = request.data.get("channel")

        if channel not in (
            Message.CHANNEL_GROUP,
            Message.CHANNEL_PERSONAL,
        ):
            return _bad_fields(
                "channel must be group or personal"
            )

        raw_text = request.data.get("text")

        if not isinstance(raw_text, str):
            return _bad_fields("text must be a string")

        try:
            text, _attachment_ids = clean_message_input(
                raw_text,
                [],
            )
        except MessageRejected as exc:
            return _bad_fields(str(exc))

        if len(text) > MAX_MESSAGE_LENGTH:
            return _bad_fields(
                "text cannot exceed 2,000 characters"
            )

        recipient = None

        if channel == Message.CHANNEL_PERSONAL:
            recipient_id = request.data.get("to_user_id")

            if not recipient_id:
                return _bad_fields(
                    "to_user_id is required for personal messages"
                )

            recipient = _find_recipient(
                event,
                recipient_id,
            )

            if recipient is None:
                return not_found()

            if recipient.id == user.id:
                return _bad_fields(
                    "You cannot send a personal message to yourself"
                )

        elif "to_user_id" in request.data:
            return _bad_fields(
                "to_user_id is only valid for personal messages"
            )

        if _rate_limited(user):
            return Response(
                {
                    "detail": (
                        "Message rate limit exceeded. "
                        "Try again shortly."
                    )
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        room = _get_meeting_room(
            event,
            occurrence_start,
        )

        with transaction.atomic():
            message = Message.objects.create(
                room=room,
                sender=user,
                sender_type=Message.SENDER_USER,
                content=text,
                channel=channel,
                recipient=recipient,
            )

            room.updated_at = timezone.now()
            room.save(update_fields=["updated_at"])

            serialized = _serialize_message(message)

            broadcast_message(
                room.id,
                {
                    "event": "message.created",
                    "meeting_chat": True,
                    "id": message.id,
                    "sender": serialized["sender"],
                    "sender_id": str(user.id),
                    "sender_name": serialized["sender"]["name"],
                    "text": text,
                    "content": text,
                    "sent_at": serialized["sent_at"],
                    "created_at": serialized["sent_at"],
                    "channel": channel,
                    "recipient_id": (
                        str(recipient.id)
                        if recipient
                        else None
                    ),
                },
            )

        return Response(
            {
                "room_id": room.id,
                **serialized,
            },
            status=status.HTTP_201_CREATED,
        )