
from django.db import transaction
from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from users.display import public_name
from users.models import User
from .models import ChatRoom, ChatRoomMember, ChatRoomResource, Message


def display_name(user):
    """Name other people see in Flo-Chat. Never the email address."""
    if user is None:
        return "FloBrain"
    return public_name(user)


def initials(name):
    parts = [p for p in name.replace(".", " ").replace("_", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def handle(user):
    """@handle from the user's name; ``@user-<id prefix>`` when there is none.

    Never built from the email address, which would reveal it.
    """
    base = "".join(ch for ch in (user.username or "").lower() if ch.isalnum() or ch in "._-")
    return "@" + (base or f"user-{user.id.hex[:8]}")


def person(user, online_ids=None):
    """A person as Flo-Chat shows them: name, @handle, initials, online."""
    from .presence import is_online

    name = display_name(user)
    online = user.id in online_ids if online_ids is not None else is_online(user.id)
    return {
        "id": str(user.id),
        "name": name,
        "handle": handle(user),
        "initials": initials(name),
        "online": online,
    }


def room_people(room):
    from .presence import online_ids

    members = [m.user for m in room.room_members.all()]
    online = online_ids([u.id for u in members])
    return members, online


class ChatRoomMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    user_name = serializers.SerializerMethodField()

    handle = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()
    online = serializers.SerializerMethodField()

    def get_user_name(self, obj):
        return display_name(obj.user)

    def get_handle(self, obj):
        return handle(obj.user)

    def get_initials(self, obj):
        return initials(display_name(obj.user))

    def get_online(self, obj):
        from .presence import is_online

        return is_online(obj.user_id)

    class Meta:
        model = ChatRoomMember
        fields = ["id", "user_id", "user_name", "handle", "initials", "online", "role", "joined_at"]
        read_only_fields = fields


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_name = serializers.SerializerMethodField()

    sender_initials = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()

    def get_attachments(self, obj):
        from .attachments import attachment_data

        return [attachment_data(a) for a in obj.attachments.all()]

    def get_sender_name(self, obj):
        return display_name(obj.sender)

    def get_sender_initials(self, obj):
        return initials(display_name(obj.sender)) if obj.sender else "FB"

    class Meta:
        model = Message
        fields = [
            "id",
            "sender_id",
            "sender_name",
            "sender_initials",
            "sender_type",
            "content",
            "attachments",
            "created_at",
        ]
        read_only_fields = fields


class RoomPeopleMixin(serializers.Serializer):
    """kind, member/online counts and, for a DM, the other person."""

    online_count = serializers.SerializerMethodField()
    peer = serializers.SerializerMethodField()

    def _people(self, obj):
        cache = self.context.setdefault("_people", {})
        if obj.pk not in cache:
            cache[obj.pk] = room_people(obj)
        return cache[obj.pk]

    def get_online_count(self, obj):
        members, online = self._people(obj)
        return len(online)

    def get_peer(self, obj):
        if obj.kind != ChatRoom.KIND_DIRECT:
            return None
        members, online = self._people(obj)
        me = self.context.get("user")
        others = [u for u in members if me is None or u.id != me.id]
        return person(others[0], online) if others else None


class ChatRoomListSerializer(RoomPeopleMixin, serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    def get_member_count(self, obj):
        return obj.members.count()

    def get_last_message(self, obj):
        message = obj.messages.order_by("-created_at").first()
        if message:
            return MessageSerializer(message).data
        return None

    class Meta:
        model = ChatRoom
        fields = [
            "id",
            "title",
            "kind",
            "peer",
            "member_count",
            "online_count",
            "last_message",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ChatRoomDetailSerializer(RoomPeopleMixin, serializers.ModelSerializer):
    created_by = serializers.SerializerMethodField()
    members = ChatRoomMemberSerializer(
        source="room_members",
        many=True,
        read_only=True,
    )

    def get_created_by(self, obj):
        user = obj.created_by
        return {
            "id": str(user.id),
            "name": display_name(user),
        }

    class Meta:
        model = ChatRoom
        fields = [
            "id",
            "title",
            "kind",
            "peer",
            "online_count",
            "created_by",
            "members",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ChatRoomCreateSerializer(serializers.ModelSerializer):
    title = PlainTextField(max_length=255, multiline=False, required=False)

    class Meta:
        model = ChatRoom
        fields = ["title"]

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["user"]

        room = ChatRoom.objects.create(
            created_by=user,
            **validated_data,
        )

        ChatRoomMember.objects.create(
            room=room,
            user=user,
            role=ChatRoomMember.ROLE_ADMIN,
        )

        return room


class ChatRoomUpdateSerializer(serializers.Serializer):
    """PATCH /api/chat/rooms/{id}/ (BE-15). Only the title is editable."""

    title = PlainTextField(max_length=255, multiline=False)


class AddMembersSerializer(serializers.Serializer):
    """POST /api/chat/rooms/{id}/members/ (BE-14)."""

    user_ids = serializers.ListField(
        child=serializers.UUIDField(),
        min_length=1,
        max_length=50,
    )

    def validate_user_ids(self, value):
        # Keep first-seen order, drop duplicates.
        unique = list(dict.fromkeys(value))
        found = set(User.objects.filter(id__in=unique).values_list("id", flat=True))
        missing = [str(uid) for uid in unique if uid not in found]
        if missing:
            raise serializers.ValidationError(
                f"Unknown user id(s): {', '.join(missing)}"
            )
        return unique


class ResourceCreateSerializer(serializers.Serializer):
    """POST /api/chat/rooms/{id}/resources/ (BE-16): exactly one id."""

    document_id = serializers.IntegerField(required=False, min_value=1)
    attachment_id = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        has_doc = "document_id" in attrs
        has_att = "attachment_id" in attrs
        if has_doc == has_att:
            raise serializers.ValidationError(
                "Provide exactly one of document_id or attachment_id."
            )
        return attrs


class ChatRoomResourceSerializer(serializers.ModelSerializer):
    resource_type = serializers.CharField(read_only=True)
    target_id = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    added_by = serializers.SerializerMethodField()

    def get_target_id(self, obj):
        return obj.document_id or obj.attachment_id

    def get_title(self, obj):
        if obj.document_id:
            return obj.document.title
        return obj.attachment.name

    def get_updated_at(self, obj):
        if obj.document_id:
            return obj.document.updated_at
        return obj.attachment.created_at

    def get_added_by(self, obj):
        if obj.added_by is None:
            return None
        return {"id": str(obj.added_by_id), "name": display_name(obj.added_by)}

    class Meta:
        model = ChatRoomResource
        fields = [
            "id", "resource_type", "target_id", "title",
            "updated_at", "added_by", "created_at",
        ]
        read_only_fields = fields


class ChatRoomResourceDetailSerializer(ChatRoomResourceSerializer):
    """Resource plus its readable body. Never exposes the /media URL."""

    document = serializers.SerializerMethodField()
    attachment = serializers.SerializerMethodField()

    def get_document(self, obj):
        if not obj.document_id:
            return None
        doc = obj.document
        return {"title": doc.title, "content": doc.content, "updated_at": doc.updated_at}

    def get_attachment(self, obj):
        if not obj.attachment_id:
            return None
        att = obj.attachment
        try:
            size = att.file.size
        except (OSError, ValueError):
            size = None
        return {"name": att.name, "size": size, "created_at": att.created_at}

    class Meta(ChatRoomResourceSerializer.Meta):
        fields = ChatRoomResourceSerializer.Meta.fields + ["document", "attachment"]
        read_only_fields = fields
