import logging
import mimetypes

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from livekit import api
from rest_framework import serializers as drf_serializers
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from docs.models import Document, DocumentAttachment
from flobrain.api_support import (
    JWTUserRateThrottle,
    V2UploadThrottle,
    authenticate,
    conflict,
    forbidden,
    not_found,
    parse_bounded_int,
    unauthorized,
    validation_error,
)
from tasks.collab_views import _validate_upload
from users.models import User

from . import events
from .attachments import INLINE_TYPES, attachment_data, max_bytes, safe_name
from .messaging import (
    MENTION_FLOBRAIN,
    MessageRejected,
    NotAMember,
    clean_message_input,
    create_user_message,
)
from .models import (
    ChatAttachment,
    ChatRoom,
    ChatRoomMember,
    ChatRoomResource,
    Message,
)
from .tasks import generate_flobrain_response
from .serializers import (
    AddMembersSerializer,
    ChatRoomCreateSerializer,
    ChatRoomDetailSerializer,
    ChatRoomListSerializer,
    ChatRoomResourceDetailSerializer,
    ChatRoomResourceSerializer,
    ChatRoomUpdateSerializer,
    MessageSerializer,
    ResourceCreateSerializer,
    display_name,
)

logger = logging.getLogger(__name__)

MESSAGES_DEFAULT_LIMIT = 50
MESSAGES_MAX_LIMIT = 100


def _get_user_or_401(request):
    """
    Get the authenticated user from the Bearer token.
    Return a 401 response if authentication fails.
    """
    user = authenticate(request)

    if not user:
        return None, unauthorized()

    return user, None


def _not_found():
    return not_found("Chat room not found.")


def _forbidden(detail):
    return forbidden(detail)


def _validation_error(errors):
    return validation_error(errors)


def _outside_directory(user, user_ids):
    """Ids the requester may not look up (reported as unknown, like missing ones)."""
    from users.directory_views import directory_scope

    visible = set(
        directory_scope(user)
        .filter(id__in=user_ids)
        .values_list("id", flat=True)
    )
    return [str(uid) for uid in user_ids if uid not in visible]


def _filter_messages(messages, params):
    """?q= text search and ?from=&to= (YYYY-MM-DD, inclusive)."""
    from datetime import date, datetime, time, timedelta

    from flobrain.sanitize import clean_text

    errors = {}
    q = clean_text(params.get("q", ""), multiline=False)

    if len(q) > 200:
        errors["q"] = ["At most 200 characters."]
    elif q:
        messages = messages.filter(content__icontains=q)

    tz = timezone.get_current_timezone()
    bounds = {}

    for key in ("from", "to"):
        raw = params.get(key)
        if not raw:
            continue
        try:
            bounds[key] = date.fromisoformat(raw)
        except ValueError:
            errors[key] = ["Use YYYY-MM-DD."]

    if (
        "from" in bounds
        and "to" in bounds
        and bounds["from"] > bounds["to"]
    ):
        errors["to"] = ["Must be on or after 'from'."]

    if errors:
        return messages, errors

    if "from" in bounds:
        messages = messages.filter(
            created_at__gte=timezone.make_aware(
                datetime.combine(bounds["from"], time.min), tz
            )
        )

    if "to" in bounds:
        end = timezone.make_aware(
            datetime.combine(bounds["to"] + timedelta(days=1), time.min), tz
        )
        messages = messages.filter(created_at__lt=end)

    return messages, {}


def _membership(room_id, user, *, lock=False):
    """The user's membership in the room, or None."""
    qs = ChatRoomMember.objects.select_related("room")

    if lock:
        qs = qs.select_for_update()

    return qs.filter(room_id=room_id, user=user).first()


def _member_payload(member):
    return {
        "user_id": str(member.user_id),
        "user_name": display_name(member.user),
        "role": member.role,
    }


class _ChatWriteView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"


class ChatRoomLiveKitTokenView(_ChatWriteView):
    """
    POST /api/chat/rooms/{room_id}/livekit-token/

    Generate a LiveKit access token for an authenticated room member.
    """

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        if not all((
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        )):
            return Response(
                {"detail": "LiveKit is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        room_name = f"flobrain-chat-{room_id}"

        token = (
            api.AccessToken(
                settings.LIVEKIT_API_KEY,
                settings.LIVEKIT_API_SECRET,
            )
            .with_identity(str(user.id))
            .with_name(display_name(user))
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
        )

        return Response(
            {
                "server_url": settings.LIVEKIT_URL,
                "room_name": room_name,
                "participant_token": token.to_jwt(),
            },
            status=status.HTTP_200_OK,
        )


class ChatRoomListView(_ChatWriteView):
    """
    GET: List all chat rooms belonging to the authenticated user.
    POST: Create a new chat room.
    """

    def get(self, request):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        rooms = (
            ChatRoom.objects
            .filter(members=user)
            .prefetch_related("room_members__user")
            .order_by("-updated_at")
        )

        serializer = ChatRoomListSerializer(
            rooms, many=True, context={"user": user}
        )

        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        data = request.data or {}
        member_ids = (
            data.get("member_ids", [])
            if hasattr(data, "get")
            else []
        )
        room_data = (
            {k: v for k, v in data.items() if k != "member_ids"}
            if hasattr(data, "items")
            else data
        )

        members = (
            AddMembersSerializer(data={"user_ids": member_ids})
            if member_ids
            else None
        )

        if members is not None and not members.is_valid():
            return _validation_error({
                "member_ids": members.errors.get(
                    "user_ids", members.errors
                )
            })

        if members is not None:
            hidden = _outside_directory(
                user, members.validated_data["user_ids"]
            )
            if hidden:
                return _validation_error({
                    "member_ids": [
                        f"Unknown user id(s): {', '.join(hidden)}"
                    ]
                })

        serializer = ChatRoomCreateSerializer(
            data=room_data,
            context={"request": request, "user": user},
        )

        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        with transaction.atomic():
            room = serializer.save()

            if members is not None:
                ChatRoomMember.objects.bulk_create(
                    [
                        ChatRoomMember(
                            room=room,
                            user_id=uid,
                            role=ChatRoomMember.ROLE_MEMBER,
                        )
                        for uid in members.validated_data["user_ids"]
                        if uid != user.id
                    ],
                    ignore_conflicts=True,
                )

        room = (
            ChatRoom.objects
            .prefetch_related("room_members__user")
            .get(pk=room.pk)
        )

        return Response(
            ChatRoomDetailSerializer(
                room, context={"user": user}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ChatRoomDetailView(_ChatWriteView):
    """
    GET: room details (members only).
    PATCH: rename the room (room admins only).
    DELETE: delete the room and close every open socket (room admins only).
    """

    def get(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        try:
            room = (
                ChatRoom.objects
                .prefetch_related("room_members__user")
                .get(pk=room_id, members=user)
            )
        except ChatRoom.DoesNotExist:
            return _not_found()

        serializer = ChatRoomDetailSerializer(
            room, context={"user": user}
        )

        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        if membership.room.kind == ChatRoom.KIND_DIRECT:
            return _validation_error({
                "detail": ["Direct messages can't be renamed."]
            })

        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can rename the room.")

        serializer = ChatRoomUpdateSerializer(data=request.data)

        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        room = membership.room
        room.title = serializer.validated_data["title"]
        room.save(update_fields=["title", "updated_at"])

        events.broadcast_event(room.id, "room.updated", title=room.title)

        room = (
            ChatRoom.objects
            .prefetch_related("room_members__user")
            .get(pk=room.pk)
        )

        return Response(
            ChatRoomDetailSerializer(
                room, context={"user": user}
            ).data,
            status=status.HTTP_200_OK,
        )

    def delete(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        if membership.room.kind == ChatRoom.KIND_DIRECT:
            return _validation_error({
                "detail": [
                    "Leave the conversation instead of deleting it."
                ]
            })

        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can delete the room.")

        with transaction.atomic():
            events.broadcast_event(room_id, "room.deleted")
            events.kick(
                room_id,
                code=events.CLOSE_CODE_ROOM_DELETED,
            )
            membership.room.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatRoomMessagesView(APIView):
    """
    GET /api/chat/rooms/{id}/messages/
    POST /api/chat/rooms/{id}/messages/
    """

    def get(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        try:
            room = ChatRoom.objects.get(
                pk=room_id,
                members=user,
            )
        except ChatRoom.DoesNotExist:
            return _not_found()

        limit = parse_bounded_int(
            request.query_params.get("limit"),
            default=MESSAGES_DEFAULT_LIMIT,
            minimum=1,
            maximum=MESSAGES_MAX_LIMIT,
        )

        raw_before = request.query_params.get("before")
        before = parse_bounded_int(
            raw_before,
            default=None,
            minimum=1,
            maximum=2**63 - 1,
        )

        errors = {}

        if limit is None:
            errors["limit"] = [
                "Must be an integer between 1 and 100."
            ]

        if raw_before not in (None, "") and before is None:
            errors["before"] = ["Must be a message id."]

        if errors:
            return _validation_error(errors)

        messages = (
            room.messages
            .select_related("sender")
            .prefetch_related("attachments")
        )

        if before is not None:
            messages = messages.filter(id__lt=before)

        messages, filter_errors = _filter_messages(
            messages, request.query_params
        )

        if filter_errors:
            return _validation_error(filter_errors)

        page = list(messages.order_by("-id")[: limit + 1])
        has_more = len(page) > limit
        page = page[:limit]
        page.reverse()

        return Response(
            {
                "results": MessageSerializer(
                    page, many=True
                ).data,
                "has_more": has_more,
                "next_before": (
                    page[0].id if has_more and page else None
                ),
            },
            status=status.HTTP_200_OK,
        )

    def get_throttles(self):
        if self.request.method == "POST":
            return [JWTUserRateThrottle()]

        return super().get_throttles()

    throttle_scope = "v2_write"

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        data = request.data if isinstance(request.data, dict) else {}

        try:
            content, ids = clean_message_input(
                data.get("content"),
                data.get("attachment_ids"),
            )
            payload = create_user_message(
                room_id, user.id, content, ids
            )
        except NotAMember:
            return _not_found()
        except MessageRejected as exc:
            return _validation_error({
                exc.field: [str(exc)]
            })

        events.broadcast_message(room_id, payload)

        if MENTION_FLOBRAIN.search(content):
            try:
                generate_flobrain_response.delay(
                    room_id, str(user.id)
                )
            except Exception:
                logger.exception(
                    "Failed to queue FloBrain response for room %s",
                    room_id,
                )

        body = dict(payload)
        body.pop("event", None)

        return Response(
            body,
            status=status.HTTP_201_CREATED,
        )


class ChatRoomMembersView(_ChatWriteView):
    """
    POST: add members (admins).
    DELETE: remove a member (admins) or leave the room (self).
    """

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        if membership.room.kind == ChatRoom.KIND_DIRECT:
            return _validation_error({
                "detail": ["Start a group chat to add more people."]
            })

        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can add members.")

        serializer = AddMembersSerializer(data=request.data)

        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        room = membership.room
        user_ids = serializer.validated_data["user_ids"]
        hidden = _outside_directory(user, user_ids)

        if hidden:
            return _validation_error({
                "user_ids": [
                    f"Unknown user id(s): {', '.join(hidden)}"
                ]
            })

        with transaction.atomic():
            existing = set(
                ChatRoomMember.objects
                .filter(room=room, user_id__in=user_ids)
                .values_list("user_id", flat=True)
            )

            new_ids = [
                uid for uid in user_ids if uid not in existing
            ]

            ChatRoomMember.objects.bulk_create(
                [
                    ChatRoomMember(
                        room=room,
                        user_id=uid,
                        role=ChatRoomMember.ROLE_MEMBER,
                    )
                    for uid in new_ids
                ],
                ignore_conflicts=True,
            )

            added = list(
                ChatRoomMember.objects
                .filter(room=room, user_id__in=new_ids)
                .select_related("user")
            )

            room.updated_at = timezone.now()
            room.save(update_fields=["updated_at"])

            for member in added:
                events.broadcast_event(
                    room.id,
                    "member.added",
                    member=_member_payload(member),
                    added_by=str(user.id),
                )

        room = (
            ChatRoom.objects
            .prefetch_related("room_members__user")
            .get(pk=room.pk)
        )

        return Response(
            {
                "added": [str(uid) for uid in new_ids],
                "already_members": [
                    str(uid)
                    for uid in user_ids
                    if uid in existing
                ],
                "room": ChatRoomDetailSerializer(
                    room, context={"user": user}
                ).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, room_id, user_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        with transaction.atomic():
            membership = _membership(
                room_id, user, lock=True
            )

            if membership is None:
                return _not_found()

            is_self = user_id == user.id

            if (
                not is_self
                and membership.role != ChatRoomMember.ROLE_ADMIN
            ):
                return _forbidden(
                    "Only room admins can remove other members."
                )

            target = (
                ChatRoomMember.objects
                .select_for_update()
                .select_related("user")
                .filter(room_id=room_id, user_id=user_id)
                .first()
            )

            if target is None:
                return not_found("Member not found.")

            room = membership.room
            payload = _member_payload(target)
            target.delete()

            remaining = (
                ChatRoomMember.objects
                .select_for_update()
                .filter(room=room)
            )

            if not remaining.exists():
                events.kick(
                    room.id,
                    code=events.CLOSE_CODE_ROOM_DELETED,
                )
                room.delete()
                return Response(
                    status=status.HTTP_204_NO_CONTENT
                )

            promoted = None

            if not remaining.filter(
                role=ChatRoomMember.ROLE_ADMIN
            ).exists():
                promoted = (
                    remaining
                    .order_by("joined_at", "id")
                    .select_related("user")
                    .first()
                )
                promoted.role = ChatRoomMember.ROLE_ADMIN
                promoted.save(update_fields=["role"])

            room.updated_at = timezone.now()
            room.save(update_fields=["updated_at"])

            events.broadcast_event(
                room.id,
                "member.removed",
                member=payload,
                removed_by=str(user.id),
                left=is_self,
            )

            if promoted is not None:
                events.broadcast_event(
                    room.id,
                    "member.promoted",
                    member=_member_payload(promoted),
                )

            events.kick(
                room.id,
                user_id=user_id,
                code=events.CLOSE_CODE_REMOVED,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatRoomResourceListView(_ChatWriteView):
    """
    GET: list linked docs (members).
    POST: link a doc you own (members).
    """

    def get(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        resources = (
            ChatRoomResource.objects
            .filter(room_id=room_id)
            .select_related(
                "document", "attachment", "added_by"
            )
        )

        return Response(
            ChatRoomResourceSerializer(
                resources, many=True
            ).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        serializer = ResourceCreateSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        data = serializer.validated_data
        target = {}

        if "document_id" in data:
            doc = Document.objects.filter(
                id=data["document_id"],
                owner=user,
            ).first()

            if doc is None:
                return not_found("Document not found.")

            target["document"] = doc
        else:
            att = DocumentAttachment.objects.filter(
                id=data["attachment_id"],
                uploaded_by=user,
            ).first()

            if att is None:
                return not_found("Attachment not found.")

            target["attachment"] = att

        room = membership.room

        with transaction.atomic():
            if ChatRoomResource.objects.filter(
                room=room, **target
            ).exists():
                return conflict("Already linked to this room.")

            resource = ChatRoomResource.objects.create(
                room=room,
                added_by=user,
                **target,
            )

            data = ChatRoomResourceSerializer(resource).data

            events.broadcast_event(
                room.id,
                "resource.added",
                resource=data,
            )

        return Response(
            data,
            status=status.HTTP_201_CREATED,
        )


class ChatRoomResourceDetailView(_ChatWriteView):
    """
    GET: read the linked doc (members).
    DELETE: unlink (adder or admin).
    """

    def _resource(self, room_id, resource_id):
        return (
            ChatRoomResource.objects
            .select_related(
                "document", "attachment", "added_by"
            )
            .filter(
                room_id=room_id,
                id=resource_id,
            )
            .first()
        )

    def get(self, request, room_id, resource_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        resource = self._resource(room_id, resource_id)

        if resource is None:
            return not_found("Resource not found.")

        return Response(
            ChatRoomResourceDetailSerializer(resource).data
        )

    def delete(self, request, room_id, resource_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        membership = _membership(room_id, user)

        if membership is None:
            return _not_found()

        resource = self._resource(room_id, resource_id)

        if resource is None:
            return not_found("Resource not found.")

        if (
            resource.added_by_id != user.id
            and membership.role != ChatRoomMember.ROLE_ADMIN
        ):
            return _forbidden(
                "Only the member who linked it or a room admin can remove it."
            )

        with transaction.atomic():
            rid = resource.id
            resource.delete()

            events.broadcast_event(
                room_id,
                "resource.removed",
                resource_id=rid,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatRoomResourceDownloadView(APIView):
    """
    Download a docs-library file linked into the room.
    """

    def get(self, request, room_id, resource_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        resource = (
            ChatRoomResource.objects
            .select_related("attachment")
            .filter(
                room_id=room_id,
                id=resource_id,
                attachment__isnull=False,
            )
            .first()
        )

        if resource is None or not resource.attachment.file:
            return not_found("Resource not found.")

        attachment = resource.attachment

        try:
            handle = attachment.file.open("rb")
        except (FileNotFoundError, ValueError):
            return not_found("Resource not found.")

        response = FileResponse(
            handle,
            as_attachment=True,
            filename=attachment.name,
            content_type=(
                mimetypes.guess_type(attachment.name)[0]
                or "application/octet-stream"
            ),
        )

        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cache-Control"] = "private, no-store"

        return response


class DirectRoomView(_ChatWriteView):
    """
    POST /api/chat/direct/ {user_id}
    """

    def post(self, request):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        serializer = AddMembersSerializer(
            data=(
                {"user_ids": [request.data.get("user_id")]}
                if hasattr(request.data, "get")
                else {}
            )
        )

        if not serializer.is_valid():
            return _validation_error({
                "user_id": ["A valid user id is required."]
            })

        other_id = serializer.validated_data["user_ids"][0]

        if other_id == user.id:
            return _validation_error({
                "user_id": ["You can't message yourself."]
            })

        if _outside_directory(user, [other_id]):
            return _validation_error({
                "user_id": [
                    f"Unknown user id(s): {other_id}"
                ]
            })

        key = ":".join(
            sorted([str(user.id), str(other_id)])
        )

        created = False

        with transaction.atomic():
            room = ChatRoom.objects.filter(
                direct_key=key
            ).first()

            if room is None:
                other = User.objects.get(id=other_id)

                room = ChatRoom.objects.create(
                    title=(
                        f"{display_name(user)} & "
                        f"{display_name(other)}"
                    )[:255],
                    created_by=user,
                    kind=ChatRoom.KIND_DIRECT,
                    direct_key=key,
                )

                created = True

            for uid in (user.id, other_id):
                ChatRoomMember.objects.get_or_create(
                    room=room,
                    user_id=uid,
                    defaults={
                        "role": ChatRoomMember.ROLE_ADMIN
                    },
                )

        room = (
            ChatRoom.objects
            .prefetch_related("room_members__user")
            .get(pk=room.pk)
        )

        return Response(
            ChatRoomDetailSerializer(
                room, context={"user": user}
            ).data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )


class ChatAttachmentUploadView(APIView):
    """
    POST /api/chat/rooms/{id}/attachments/
    """

    throttle_classes = [V2UploadThrottle]

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        files = request.FILES.getlist("file")

        if len(files) != 1:
            return _validation_error({
                "file": [
                    "Send exactly one file in the 'file' field."
                ]
            })

        upload = files[0]

        try:
            ext, content_type = _validate_upload(
                upload,
                max_bytes=max_bytes(),
            )
        except drf_serializers.ValidationError as exc:
            return _validation_error({
                "file": [str(d) for d in exc.detail]
            })

        kind = (
            ChatAttachment.KIND_IMAGE
            if content_type.startswith("image/")
            else ChatAttachment.KIND_FILE
        )

        name = safe_name(upload.name)
        stem, dot, _ = name.rpartition(".")

        name = (
            f"{stem or name}.{ext}"
            if dot
            else f"{name}.{ext}"
        )

        attachment = ChatAttachment(
            room_id=room_id,
            uploaded_by=user,
            original_name=name,
            content_type=content_type,
            size=upload.size,
            kind=kind,
        )

        attachment.file.save(
            f"upload.{ext}",
            upload,
            save=False,
        )
        attachment.save()

        return Response(
            attachment_data(attachment),
            status=status.HTTP_201_CREATED,
        )


class ChatAttachmentDownloadView(APIView):
    """
    Download an attachment or serve a safe raster image inline.
    """

    def get(self, request, room_id, attachment_id):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        attachment = (
            ChatAttachment.objects
            .filter(
                id=attachment_id,
                room_id=room_id,
            )
            .filter(
                Q(message__isnull=False)
                | Q(uploaded_by=user)
            )
            .first()
        )

        if attachment is None:
            return _not_found()

        try:
            handle = attachment.file.open("rb")
        except (FileNotFoundError, ValueError):
            return _not_found()

        response = FileResponse(
            handle,
            as_attachment=(
                attachment.content_type not in INLINE_TYPES
            ),
            filename=attachment.original_name,
            content_type=attachment.content_type,
        )

        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cache-Control"] = "private, no-store"

        return response