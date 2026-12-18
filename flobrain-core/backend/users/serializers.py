"""
Auth serializers for register/login using users.models.User.
"""
from django.contrib.auth.hashers import make_password, check_password
from rest_framework import serializers

from flobrain.sanitize import PlainTextField

from .models import User, UserPreferences, PresetPreferences

# Django Model adds .objects and .DoesNotExist at runtime; type checker needs a hint
_UserManager = getattr(User, "objects")
_DoesNotExist = getattr(User, "DoesNotExist", Exception)


class RegisterSerializer(serializers.Serializer):
    """Accepts name, email, password. Phone optional (stored in username or ignored)."""
    name = serializers.CharField(max_length=150, required=True)
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, min_length=8, required=True)
    phone = serializers.CharField(required=False, allow_blank=True)

    def validate_email(self, value):
        if _UserManager.filter(email=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value

    def create(self, validated_data):
        user = _UserManager.create(
            username=validated_data.get("name") or validated_data["email"],
            email=validated_data["email"],
            password_hash=make_password(validated_data["password"]),
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        try:
            user = _UserManager.get(email=attrs["email"])
        except _DoesNotExist:
            raise serializers.ValidationError("Invalid credentials")
        if not check_password(attrs["password"], user.password_hash):
            raise serializers.ValidationError("Invalid credentials")
        attrs["user"] = user
        return attrs


class ProfileSerializer(serializers.Serializer):
    """Profile read/update: fullName (username), email, specialization."""
    fullName = PlainTextField(max_length=150, multiline=False, required=False, allow_blank=True, source="username")
    email = serializers.EmailField(required=False)
    specialization = PlainTextField(max_length=100, multiline=False, required=False, allow_blank=True)

    def validate_email(self, value):
        user = self.context.get("user")
        if user and _UserManager.filter(email=value).exclude(id=user.id).exists():
            raise serializers.ValidationError("Email is already in use.")
        return value

    def update(self, instance, validated_data):
        if "username" in validated_data:
            instance.username = validated_data["username"] or instance.email
        if "email" in validated_data:
            instance.email = validated_data["email"]
        instance.save(update_fields=["username", "email"])
        if "specialization" in validated_data:
            from .models import UserProfile

            profile = UserProfile.for_user(instance)
            profile.specialization = validated_data["specialization"]
            profile.save(update_fields=["specialization", "updated_at"])
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    """Change password: current_password, new_password. User from context."""
    current_password = serializers.CharField(write_only=True, required=True)
    new_password = serializers.CharField(write_only=True, min_length=8, required=True)

    def validate_current_password(self, value):
        user = self.context.get("user")
        if not user or not check_password(value, user.password_hash):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def save(self, **kwargs):
        user = self.context["user"]
        user.password_hash = make_password(self.validated_data["new_password"])
        user.save(update_fields=["password_hash"])
        return user


class DeleteAccountSerializer(serializers.Serializer):
    """Confirm account deletion with current password. User from context."""
    password = serializers.CharField(write_only=True, required=True)

    def validate_password(self, value):
        user = self.context.get("user")
        if not user or not check_password(value, user.password_hash):
            raise serializers.ValidationError("Password is incorrect.")
        return value


class PresetPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = PresetPreferences
        fields = ['id', 'name', 'description', 'settings']


class UserPreferencesSerializer(serializers.ModelSerializer):
    preset_detail = PresetPreferencesSerializer(source='preset', read_only=True, allow_null=True)

    class Meta:
        model = UserPreferences
        fields = ['id', 'preset', 'preset_detail', 'overrides', 'updated_at']
        read_only_fields = ['id', 'updated_at']

    def create(self, validated_data):
        user = self.context.get('user') or self.context['request'].user
        validated_data['user'] = user
        return super().create(validated_data)