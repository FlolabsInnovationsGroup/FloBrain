import hashlib
import logging
from datetime import datetime, timezone
from typing import cast, Optional

from django.core.exceptions import ObjectDoesNotExist
from django.db import DatabaseError, IntegrityError, transaction
from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from memory.services import purge_owner_memories
from teams.models import TeamMember

from .jwt_utils import decode_token, make_access_token, make_refresh_token
from .models import User, UserPreferences, PresetPreferences, BlacklistedRefreshToken, UserRole
from .serializers import (
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserPreferencesSerializer,
    PresetPreferencesSerializer,
)
from flobrain.api_errors import bad_request, conflict, not_found, server_error, unauthorized, validation_error

logger = logging.getLogger(__name__)
_UserManager = getattr(User, "objects")


def home(request):
    return JsonResponse({"message": "Welcome to the users home page!"})


# --- Auth API (moved from root api app); uses users.models.User ---

class RegisterView(APIView):
    def post(self, request):
        try:
            serializer = RegisterSerializer(data=request.data)
            if serializer.is_valid():
                user = cast(User, serializer.save())
                return Response(
                    {
                        "access_token": make_access_token(str(user.id)),
                        "refresh_token": make_refresh_token(str(user.id)),
                        "userId": str(user.id),
                    },
                    status=status.HTTP_201_CREATED,
                )
            return validation_error(serializer.errors)
        except IntegrityError:
            return conflict("Email is already registered")
        except DatabaseError:
            logger.exception("Registration failed: database error")
            return server_error("Registration failed. Please try again later.")
        except Exception:
            logger.exception("Registration failed")
            return server_error("Registration failed. Please try again later.")


class LoginView(APIView):
    def post(self, request):
        try:
            data = request.data if request.data is not None else {}
            serializer = LoginSerializer(data=data)
            if serializer.is_valid():
                validated = serializer.validated_data
                assert validated is not None
                user = cast(User, validated["user"])  # type: ignore[reportIndexIssue]
                return Response(
                    {
                        "access_token": make_access_token(str(user.id)),
                        "refresh_token": make_refresh_token(str(user.id)),
                        "userId": str(user.id),
                    },
                )
            errors = serializer.errors
            if set(errors) - {"non_field_errors"}:
                # A required field is missing or malformed.
                return validation_error(errors)
            return unauthorized("Invalid email or password.")
        except Exception:
            logger.exception("Login failed")
            return server_error("Authentication service unavailable.")


def _hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LogoutView(APIView):
    """
    POST with userId and refresh_token. Blacklists the refresh token server-side.
    refresh_token is required — logout without it would succeed without revoking the token.
    Requires a valid Bearer access token.
    """

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            user_id = str(user.id)
            refresh_token = request.data.get("refresh_token") or request.data.get("refresh")
            if not refresh_token:
                return validation_error({"refresh_token": ["This field is required."]})

            payload = decode_token(refresh_token)
            if payload and payload.get("type") == "refresh" and payload.get("sub") == user_id:
                exp = payload.get("exp")
                expires_at = (
                    datetime.fromtimestamp(exp, tz=timezone.utc)
                    if exp is not None
                    else datetime.now(timezone.utc)
                )
                token_hash = _hash_refresh_token(refresh_token)
                BlacklistedRefreshToken.objects.update_or_create(
                    token_hash=token_hash,
                    defaults={"expires_at": expires_at},
                )
            else:
                # Token doesn't belong to this user or is not a refresh token
                return bad_request("Invalid refresh token.")

            return Response({"message": "Logged out successfully"})
        except Exception:
            logger.exception("Logout failed")
            return server_error("Logout failed. Please clear browser data.")


class RefreshView(APIView):
    def post(self, request):
        try:
            refresh = request.data.get("refresh")
            if not refresh:
                return validation_error({"refresh": ["This field is required."]})
            payload = decode_token(refresh)
            if not payload or payload.get("type") != "refresh":
                return unauthorized("Invalid or expired refresh token")
            if BlacklistedRefreshToken.objects.filter(token_hash=_hash_refresh_token(refresh)).exists():
                return unauthorized("Token has been revoked. Please sign in again.")
            user_id = payload.get("sub")
            if not user_id:
                return unauthorized("Invalid token")
            if not getattr(User, "objects").filter(id=user_id).exists():
                return unauthorized("User not found")
            return Response({"access": make_access_token(user_id)})
        except Exception:
            return unauthorized("Invalid or expired token")

def get_user_from_request(request) -> Optional[User]:
    """Extract User from Authorization: Bearer <access_token>. Returns None if invalid/missing."""
    auth = request.META.get("HTTP_AUTHORIZATION") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    try:
        return _UserManager.get(id=user_id)
    except (User.DoesNotExist, AttributeError):
        return None


def _profile_payload(user):
    from .models import UserProfile

    profile = UserProfile.objects.filter(user=user).first()
    lead_team_ids = sorted(
        TeamMember.objects.filter(user=user, role="lead").values_list("team_id", flat=True)
    )
    return {
        "id": str(user.id),
        "fullName": getattr(user, "username", None) or user.email or "",
        "email": user.email,
        "designation": profile.designation if profile else "",
        "specialization": profile.specialization if profile else "",
        # What the UI may show; every endpoint still enforces its own rules.
        "roles": sorted(user.roles.values_list("name", flat=True)),
        "is_admin": user.roles.filter(name="admin").exists(),
        "is_team_lead": bool(lead_team_ids),
        "lead_team_ids": lead_team_ids,
    }


class ProfileView(APIView):
    """GET: return current user profile. PATCH: update fullName and email. Requires Bearer token."""

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        return Response(_profile_payload(user))

    def patch(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        # Normalize fullName -> username for serializer
        payload = dict(request.data) if request.data else {}
        if "fullName" in payload and "username" not in payload:
            payload["username"] = payload["fullName"]
        serializer = ProfileSerializer(
            instance=user,
            data=payload,
            partial=True,
            context={"user": user},
        )
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        serializer.save()
        return Response(_profile_payload(user))


class ChangePasswordView(APIView):
    """POST: change password. Body: current_password, new_password. Requires Bearer token."""

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        serializer = ChangePasswordSerializer(
            data=request.data or {},
            context={"user": user},
        )
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        serializer.save()
        return Response({"message": "Password updated successfully"})


class DeleteAccountView(APIView):
    """POST: delete account. Body: password. Requires Bearer token. Irreversible."""

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        serializer = DeleteAccountSerializer(
            data=request.data or {},
            context={"user": user},
        )
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        user_id = str(user.id)
        with transaction.atomic():
            # Memory rows go with the account; derived stores are cleaned after commit
            cleanup_memories = purge_owner_memories(user_id)
            user.delete()
            transaction.on_commit(cleanup_memories)
        logger.info("User account deleted: %s", user_id)
        return Response({"message": "Account deleted successfully"})


class UserPreferencesListCreateView(APIView):

    def get(self, request, pk=None):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            prefs = UserPreferences.objects.filter(user=user).select_related('preset')
            serializer = UserPreferencesSerializer(prefs, many=True)
            return Response(serializer.data)
        except Exception:
            logger.exception("Failed to fetch user preferences")
            return server_error("Failed to fetch preferences.")

    def post(self, request, pk=None):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            serializer = UserPreferencesSerializer(data=request.data, context={'request': request, 'user': user})
            if serializer.is_valid():
                serializer.save(user=user)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return validation_error(serializer.errors)
        except IntegrityError:
            return conflict("Duplicate preference key")
        except Exception:
            logger.exception("Failed to create preference")
            return server_error("Failed to create preference.")

    def patch(self, request, pk=None):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            preference = UserPreferences.objects.get(id=pk, user=user)
            serializer = UserPreferencesSerializer(preference, data=request.data, partial=True, context={'request': request, 'user': user})
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return validation_error(serializer.errors)
        except ObjectDoesNotExist:
            return not_found("Preference not found")
        except Exception:
            logger.exception("Failed to update preference")
            return server_error("Failed to update preference.")

    def delete(self, request, pk=None):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        try:
            preference = UserPreferences.objects.get(id=pk, user=user)
            preference.delete()
            return Response({"message": "Preference deleted successfully"}, status=status.HTTP_204_NO_CONTENT)
        except ObjectDoesNotExist:
            return not_found("Preference not found")
        except Exception:
            logger.exception("Failed to delete preference")
            return server_error("Failed to delete preference.")


class PresetPreferencesListView(APIView):
    def get(self, request):
        try:
            presets = PresetPreferences.objects.all()
            serializer = PresetPreferencesSerializer(presets, many=True)
            return Response(serializer.data)
        except Exception:
            logger.exception("Failed to fetch presets")
            return server_error("Failed to fetch presets.")
