
from django.db import transaction
from rest_framework import serializers

from flobrain.sanitize import PlainTextField
from users.models import User
from .models import ChatRoom, ChatRoomMember, ChatRoomResource, Message


def display_name(user):
    if user is None:
        return "FloBrain"
    return getattr(user, "full_name", None) or user.username or user.email


class ChatRoomMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    user_name = serializers.SerializerMethodField()

    def get_user_name(self, obj):
        return getattr(obj.user, "full_name", None) or obj.user.email

    class Meta:
        model = ChatRoomMember
        fields = ["id", "user_id", "user_name", "role", "joined_at"]
        read_only_fields = fields


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_name = serializers.SerializerMethodField()

    def get_sender_name(self, obj):
        if obj.sender:
            return getattr(obj.sender, "full_name", None) or obj.sender.email
        return "FloBrain"

    class Meta:
        model = Message
        fields = [
            "id",
            "sender_id",
            "sender_name",
            "sender_type",
            "content",
            "created_at",
        ]
        read_only_fields = fields


class ChatRoomListSerializer(serializers.ModelSerializer):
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
            "member_count",
            "last_message",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ChatRoomDetailSerializer(serializers.ModelSerializer):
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
            "name": getattr(user, "full_name", None) or user.email,
        }

    class Meta:
        model = ChatRoom
        fields = [
            "id",
            "title",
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
