from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from docs.models import Document, DocumentAttachment
from flobrain.api_support import JWTUserRateThrottle, authenticate, parse_bounded_int

from . import events
from .models import ChatRoom, ChatRoomMember, ChatRoomResource, Message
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

MESSAGES_DEFAULT_LIMIT = 50
MESSAGES_MAX_LIMIT = 100


def _get_user_or_401(request):
    """
    Get the authenticated user from the Bearer token.
    Return a 401 response if authentication fails.
    """
    user = authenticate(request)

    if not user:
        return None, Response(
            {
                "error": "Authentication required",
                "details": "Valid Bearer token required",
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )

    return user, None


def _not_found():
    return Response(
        {"error": "Not found", "details": "Chat room not found"},
        status=status.HTTP_404_NOT_FOUND,
    )


def _forbidden(details):
    return Response(
        {"error": "Forbidden", "details": details},
        status=status.HTTP_403_FORBIDDEN,
    )


def _validation_error(errors):
    return Response(
        {"error": "Validation failed", "details": errors},
        status=status.HTTP_400_BAD_REQUEST,
    )


def _membership(room_id, user, *, lock=False):
    """The user's membership in the room, or None.

    Non-members get the same 404 as a missing room so room ids don't leak.
    """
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
            .prefetch_related("room_members", "messages")
            .order_by("-updated_at")
        )

        serializer = ChatRoomListSerializer(rooms, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user, error_response = _get_user_or_401(request)

        if error_response:
            return error_response

        serializer = ChatRoomCreateSerializer(
            data=request.data or {},
            context={
                "request": request,
                "user": user,
            },
        )

        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        room = serializer.save()

        return Response(
            ChatRoomDetailSerializer(room).data,
            status=status.HTTP_201_CREATED,
        )


class ChatRoomDetailView(_ChatWriteView):
    """
    GET:    room details (members only).
    PATCH:  rename the room (room admins only).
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
                .get(
                    pk=room_id,
                    members=user,
                )
            )

        except ChatRoom.DoesNotExist:
            return _not_found()

        serializer = ChatRoomDetailSerializer(room)

        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, room_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        membership = _membership(room_id, user)
        if membership is None:
            return _not_found()
        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can rename the room.")

        serializer = ChatRoomUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        room = membership.room
        room.title = serializer.validated_data["title"]
        room.save(update_fields=["title", "updated_at"])

        events.broadcast_event(room.id, "room.updated", title=room.title)

        room = ChatRoom.objects.prefetch_related("room_members__user").get(pk=room.pk)
        return Response(ChatRoomDetailSerializer(room).data, status=status.HTTP_200_OK)

    def delete(self, request, room_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        membership = _membership(room_id, user)
        if membership is None:
            return _not_found()
        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can delete the room.")

        with transaction.atomic():
            events.broadcast_event(room_id, "room.deleted")
            events.kick(room_id, code=events.CLOSE_CODE_ROOM_DELETED)
            membership.room.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatRoomMessagesView(APIView):
    """
    GET /api/chat/rooms/{id}/messages/?before=<message_id>&limit=<1..100>

    Returns the newest ``limit`` messages older than ``before`` (or the
    newest overall), ordered oldest -> newest for display:
    ``{"results": [...], "has_more": bool, "next_before": id | null}``.
    Pass ``next_before`` as ``before`` to load the previous page.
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
            raw_before, default=None, minimum=1, maximum=2**63 - 1
        )
        errors = {}
        if limit is None:
            errors["limit"] = ["Must be an integer between 1 and 100."]
        if raw_before not in (None, "") and before is None:
            errors["before"] = ["Must be a message id."]
        if errors:
            return _validation_error(errors)

        messages = room.messages.select_related("sender")
        if before is not None:
            messages = messages.filter(id__lt=before)

        # Fetch one extra row to know whether an older page exists.
        page = list(messages.order_by("-id")[: limit + 1])
        has_more = len(page) > limit
        page = page[:limit]
        page.reverse()

        return Response(
            {
                "results": MessageSerializer(page, many=True).data,
                "has_more": has_more,
                "next_before": page[0].id if has_more and page else None,
            },
            status=status.HTTP_200_OK,
        )


class ChatRoomMembersView(_ChatWriteView):
    """
    POST   /api/chat/rooms/{id}/members/             add members (admins)
    DELETE /api/chat/rooms/{id}/members/{user_id}/   remove a member (admins)
                                                     or leave the room (self)

    Last-admin rule: if the last admin leaves while other members remain,
    the longest-standing remaining member is promoted to admin. If the last
    member leaves, the room is deleted.
    """

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        membership = _membership(room_id, user)
        if membership is None:
            return _not_found()
        if membership.role != ChatRoomMember.ROLE_ADMIN:
            return _forbidden("Only room admins can add members.")

        serializer = AddMembersSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        room = membership.room
        user_ids = serializer.validated_data["user_ids"]

        with transaction.atomic():
            existing = set(
                ChatRoomMember.objects.filter(room=room, user_id__in=user_ids)
                .values_list("user_id", flat=True)
            )
            new_ids = [uid for uid in user_ids if uid not in existing]
            ChatRoomMember.objects.bulk_create(
                [
                    ChatRoomMember(room=room, user_id=uid, role=ChatRoomMember.ROLE_MEMBER)
                    for uid in new_ids
                ],
                ignore_conflicts=True,
            )
            added = list(
                ChatRoomMember.objects.filter(room=room, user_id__in=new_ids)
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

        room = ChatRoom.objects.prefetch_related("room_members__user").get(pk=room.pk)
        return Response(
            {
                "added": [str(uid) for uid in new_ids],
                "already_members": [str(uid) for uid in user_ids if uid in existing],
                "room": ChatRoomDetailSerializer(room).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, room_id, user_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        with transaction.atomic():
            membership = _membership(room_id, user, lock=True)
            if membership is None:
                return _not_found()

            is_self = user_id == user.id
            if not is_self and membership.role != ChatRoomMember.ROLE_ADMIN:
                return _forbidden("Only room admins can remove other members.")

            target = (
                ChatRoomMember.objects.select_for_update()
                .select_related("user")
                .filter(room_id=room_id, user_id=user_id)
                .first()
            )
            if target is None:
                return Response(
                    {"error": "Not found", "details": "Member not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            room = membership.room
            payload = _member_payload(target)
            target.delete()

            remaining = ChatRoomMember.objects.select_for_update().filter(room=room)
            if not remaining.exists():
                events.kick(room.id, code=events.CLOSE_CODE_ROOM_DELETED)
                room.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)

            promoted = None
            if not remaining.filter(role=ChatRoomMember.ROLE_ADMIN).exists():
                promoted = remaining.order_by("joined_at", "id").select_related("user").first()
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
                    room.id, "member.promoted", member=_member_payload(promoted)
                )
            events.kick(room.id, user_id=user_id, code=events.CLOSE_CODE_REMOVED)

        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatRoomResourceListView(_ChatWriteView):
    """
    GET  /api/chat/rooms/{id}/resources/   list linked docs (members)
    POST /api/chat/rooms/{id}/resources/   link a doc you own (members)
    """

    def get(self, request, room_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        if _membership(room_id, user) is None:
            return _not_found()

        resources = (
            ChatRoomResource.objects.filter(room_id=room_id)
            .select_related("document", "attachment", "added_by")
        )
        return Response(
            ChatRoomResourceSerializer(resources, many=True).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request, room_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        membership = _membership(room_id, user)
        if membership is None:
            return _not_found()

        serializer = ResourceCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error(serializer.errors)

        data = serializer.validated_data
        target = {}
        if "document_id" in data:
            # Owner-scoped like the docs API: someone else's doc is a 404.
            doc = Document.objects.filter(id=data["document_id"], owner=user).first()
            if doc is None:
                return Response(
                    {"error": "Not found", "details": "Document not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )
            target["document"] = doc
        else:
            att = DocumentAttachment.objects.filter(
                id=data["attachment_id"], uploaded_by=user
            ).first()
            if att is None:
                return Response(
                    {"error": "Not found", "details": "Attachment not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )
            target["attachment"] = att

        room = membership.room
        with transaction.atomic():
            if ChatRoomResource.objects.filter(room=room, **target).exists():
                return Response(
                    {"error": "Conflict", "details": "Already linked to this room"},
                    status=status.HTTP_409_CONFLICT,
                )
            resource = ChatRoomResource.objects.create(room=room, added_by=user, **target)
            data = ChatRoomResourceSerializer(resource).data
            events.broadcast_event(room.id, "resource.added", resource=data)

        return Response(data, status=status.HTTP_201_CREATED)


class ChatRoomResourceDetailView(_ChatWriteView):
    """
    GET    /api/chat/rooms/{id}/resources/{rid}/   read the linked doc (members)
    DELETE /api/chat/rooms/{id}/resources/{rid}/   unlink (adder or admin)
    """

    def _resource(self, room_id, resource_id):
        return (
            ChatRoomResource.objects.select_related("document", "attachment", "added_by")
            .filter(room_id=room_id, id=resource_id)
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
            return Response(
                {"error": "Not found", "details": "Resource not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ChatRoomResourceDetailSerializer(resource).data)

    def delete(self, request, room_id, resource_id):
        user, error_response = _get_user_or_401(request)
        if error_response:
            return error_response

        membership = _membership(room_id, user)
        if membership is None:
            return _not_found()
        resource = self._resource(room_id, resource_id)
        if resource is None:
            return Response(
                {"error": "Not found", "details": "Resource not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        if (
            resource.added_by_id != user.id
            and membership.role != ChatRoomMember.ROLE_ADMIN
        ):
            return _forbidden("Only the member who linked it or a room admin can remove it.")

        with transaction.atomic():
            rid = resource.id
            resource.delete()
            events.broadcast_event(room_id, "resource.removed", resource_id=rid)

        return Response(status=status.HTTP_204_NO_CONTENT)
