"""
Auth serializers for register/login using users.models.User.
"""
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from flobrain.sanitize import PlainTextField

from .models import User, UserPreferences, PresetPreferences

# Django Model adds .objects and .DoesNotExist at runtime; type checker needs a hint
_UserManager = getattr(User, "objects")
_DoesNotExist = getattr(User, "DoesNotExist", Exception)


def _normalize_email(value):
    return (value or "").strip().lower()


def _check_password_strength(password, *, email="", username=""):
    """Run settings.AUTH_PASSWORD_VALIDATORS (length, common, numeric, similarity)."""
    probe = User(email=email or "", username=username or "")
    try:
        validate_password(password, user=probe)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))


class RegisterSerializer(serializers.Serializer):
    """Accepts name, email, password. Phone optional (stored in username or ignored)."""
    name = serializers.CharField(max_length=150, required=True)
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, min_length=8, required=True)
    phone = serializers.CharField(required=False, allow_blank=True)

    def validate_email(self, value):
        value = _normalize_email(value)
        if _UserManager.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value

    def validate(self, attrs):
        try:
            _check_password_strength(
                attrs["password"], email=attrs.get("email", ""), username=attrs.get("name", "")
            )
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": exc.detail})
        return attrs

    def create(self, validated_data):
        user = _UserManager.create(
            username=validated_data.get("name") or validated_data["email"],
            email=validated_data["email"],
            password_hash=make_password(validated_data["password"]),
        )
        return user


_DUMMY_HASH = make_password("flobrain-timing-equaliser")


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = _UserManager.filter(email__iexact=_normalize_email(attrs["email"])).first()
        if user is None:
            # Same work as a wrong password, so timing doesn't reveal which emails exist.
            check_password(attrs["password"], _DUMMY_HASH)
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
        value = _normalize_email(value)
        user = self.context.get("user")
        if user and _UserManager.filter(email__iexact=value).exclude(id=user.id).exists():
            raise serializers.ValidationError("Email is already in use.")
        return value

    def update(self, instance, validated_data):
        if "username" in validated_data:
            instance.username = validated_data["username"] or instance.email
        fields = ["username", "email"]
        self.email_changed = False
        if "email" in validated_data and validated_data["email"] != _normalize_email(instance.email):
            instance.email = validated_data["email"]
            # A new address must be confirmed again before email-matched data is linked.
            instance.email_verified_at = None
            fields.append("email_verified_at")
            self.email_changed = True
        instance.save(update_fields=fields)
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

    def validate(self, attrs):
        user = self.context.get("user")
        try:
            _check_password_strength(
                attrs["new_password"],
                email=getattr(user, "email", ""),
                username=getattr(user, "username", "") or "",
            )
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"new_password": exc.detail})
        return attrs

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

class PasswordResetConfirmSerializer(serializers.Serializer):
    """new_password for a user who proved the address with a reset code."""

    new_password = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_new_password(self, value):
        user = self.context["user"]
        _check_password_strength(value, email=user.email, username=user.username)
        return value

    def save(self, **kwargs):
        user = self.context["user"]
        user.password_hash = make_password(self.validated_data["new_password"])
        update = ["password_hash"]
        # Receiving the code proves the address too.
        if user.email_verified_at is None:
            from django.utils import timezone

            user.email_verified_at = timezone.now()
            update.append("email_verified_at")
        user.save(update_fields=update)
        return user
