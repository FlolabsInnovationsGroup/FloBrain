import hashlib
import logging
from datetime import datetime, timezone
from typing import cast, Optional

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone as dj_timezone
from django.db import DatabaseError, IntegrityError, transaction
from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from memory.services import purge_owner_memories
from teams.models import TeamMember
from teams.permissions import can_create_teams

from .auth_security import (
    AuthRateThrottle,
    LoginLockout,
    issue_tokens,
    refresh_token_hash,
    revoke_all_tokens,
    revoke_session_of,
    find_user_by_email,
    user_for_token,
    user_for_verification_token,
)
from . import email_codes
from .email_codes import PASSWORD_RESET, VERIFY_EMAIL
from .jwt_utils import decode_token
from .models import User, UserPreferences, PresetPreferences, BlacklistedRefreshToken, UserRole
from .serializers import (
    ChangePasswordSerializer,
    PasswordResetConfirmSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserPreferencesSerializer,
    PresetPreferencesSerializer,
)
from flobrain.api_errors import bad_request, conflict, error_response, not_found, server_error, unauthorized, validation_error

logger = logging.getLogger(__name__)
_UserManager = getattr(User, "objects")


def home(request):
    return JsonResponse({"message": "Welcome to the users home page!"})


# --- Auth API (moved from root api app); uses users.models.User ---

class RegisterView(APIView):
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        try:
            serializer = RegisterSerializer(data=request.data)
            if serializer.is_valid():
                user = cast(User, serializer.save())
                # Best effort: the account works without it, but email-matched data
                # (the Notion mirror) is only linked once the address is confirmed.
                sent = email_codes.send_code(user, VERIFY_EMAIL).sent
                return Response(
                    {**issue_tokens(user), "email_code_sent": sent},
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


LOCKED_OUT_MESSAGE = "Too many failed sign-in attempts. Try again in 15 minutes."


class LoginView(APIView):
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        try:
            data = request.data if request.data is not None else {}
            email = data.get("email") if hasattr(data, "get") else None
            if isinstance(email, str) and LoginLockout.is_locked(email):
                response = error_response(LOCKED_OUT_MESSAGE, status.HTTP_429_TOO_MANY_REQUESTS)
                response["Retry-After"] = str(LoginLockout.window())
                return response
            serializer = LoginSerializer(data=data)
            if serializer.is_valid():
                validated = serializer.validated_data
                assert validated is not None
                user = cast(User, validated["user"])  # type: ignore[reportIndexIssue]
                LoginLockout.clear(email)
                return Response(issue_tokens(user))
            errors = serializer.errors
            if set(errors) - {"non_field_errors"}:
                # A required field is missing or malformed.
                return validation_error(errors)
            LoginLockout.record_failure(email)
            return unauthorized("Invalid email or password.")
        except Exception:
            logger.exception("Login failed")
            return server_error("Authentication service unavailable.")


def _hash_refresh_token(token: str) -> str:
    return refresh_token_hash(token)


def _blacklist_refresh(token: str, payload: dict) -> None:
    exp = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp, tz=timezone.utc)
        if exp is not None
        else datetime.now(timezone.utc)
    )
    BlacklistedRefreshToken.objects.update_or_create(
        token_hash=_hash_refresh_token(token),
        defaults={"expires_at": expires_at},
    )


def _retire_for_rotation(token: str, payload: dict) -> bool:
    """Blacklist a refresh token being rotated. False if another request already did.

    A plain insert against the unique hash, so of two refreshes racing with the
    same token only one gets new tokens.
    """
    exp = payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp, tz=timezone.utc) if exp is not None else datetime.now(timezone.utc)
    )
    try:
        with transaction.atomic():
            BlacklistedRefreshToken.objects.create(
                token_hash=_hash_refresh_token(token), expires_at=expires_at
            )
    except IntegrityError:
        return False
    return True


class LogoutView(APIView):
    """
    POST with refresh_token. Ends the sign-in session server-side: the refresh
    token is blacklisted and the session revoked, so its access tokens stop
    working too. Requires a valid Bearer access token.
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
            if not (payload and payload.get("type") == "refresh" and payload.get("sub") == user_id):
                # Token doesn't belong to this user or is not a refresh token
                return bad_request("Invalid refresh token.")

            _blacklist_refresh(refresh_token, payload)
            revoke_session_of(payload)
            # The access token used for this request may belong to the same session or,
            # for tokens issued before sessions existed, to none: revoke it as well.
            access_payload = getattr(request, "_flobrain_token_payload", None) or {}
            if access_payload.get("sid") and access_payload.get("sid") != payload.get("sid"):
                revoke_session_of(access_payload)

            return Response({"message": "Logged out successfully"})
        except Exception:
            logger.exception("Logout failed")
            return server_error("Logout failed. Please clear browser data.")


class RefreshView(APIView):
    """POST {refresh}: rotate the refresh token.

    Returns a new access token and a new refresh token for the same session; the
    old refresh token is blacklisted. Presenting an already-rotated refresh token
    again means it was copied, so the whole session is revoked.
    """

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        try:
            refresh = request.data.get("refresh") or request.data.get("refresh_token")
            if not refresh:
                return validation_error({"refresh": ["This field is required."]})
            payload = decode_token(refresh)
            if not payload or payload.get("type") != "refresh":
                return unauthorized("Invalid or expired refresh token")
            retired = BlacklistedRefreshToken.objects.filter(token_hash=_hash_refresh_token(refresh)).first()
            if retired is not None:
                # Reuse of a rotated or signed-out token means it was copied: end the
                # session. A few seconds' grace covers two tabs refreshing at once.
                grace = int(getattr(settings, "REFRESH_REUSE_GRACE_SECONDS", 30))
                if (dj_timezone.now() - retired.created_at).total_seconds() > grace:
                    revoke_session_of(payload)
                return unauthorized("Token has been revoked. Please sign in again.")
            user, payload = user_for_token(refresh, "refresh")
            if user is None or payload is None:
                return unauthorized("Invalid or expired refresh token")
            if not _retire_for_rotation(refresh, payload):
                return unauthorized("Token has been revoked. Please sign in again.")
            tokens = issue_tokens(user, sid=payload.get("sid"))
            return Response({
                "access": tokens["access_token"],
                "refresh": tokens["refresh_token"],
                # Same names as sign-in, for clients that share the handler.
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
            })
        except Exception:
            logger.exception("Token refresh failed")
            return unauthorized("Invalid or expired token")


def _field(request, name):
    return request.data.get(name) if hasattr(request.data, "get") else None


def _too_soon(retry_after: int):
    response = error_response(
        f"Please wait {retry_after} seconds before asking for another code.",
        status.HTTP_429_TOO_MANY_REQUESTS,
    )
    response["Retry-After"] = str(retry_after)
    return response


class VerifyEmailView(APIView):
    """POST {code}: confirm the signed-in user's address with the emailed code.

    POST {token} still accepts the link sent by earlier versions.
    """

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        code = _field(request, "code")
        if code is not None:
            user = get_user_from_request(request)
            if not user:
                return unauthorized()
            if user.email_verified_at is not None:
                return Response({"message": "Email is already confirmed.", "email_verified": True})
            if not email_codes.is_code_shaped(code):
                return validation_error({"code": ["Enter the 6-digit code from the email."]})
            if email_codes.check_code(user, VERIFY_EMAIL, code) is None:
                return bad_request("This code is wrong or has expired. Check the email or ask for a new code.")
            return self._confirm(user)

        token = _field(request, "token")
        if not isinstance(token, str) or not token or len(token) > 1000:
            return validation_error({"code": ["This field is required."]})
        user = user_for_verification_token(token)
        if user is None:
            return bad_request("This confirmation link is invalid or has expired.")
        return self._confirm(user)

    @staticmethod
    def _confirm(user):
        if user.email_verified_at is None:
            user.email_verified_at = dj_timezone.now()
            user.save(update_fields=["email_verified_at"])
            # Link the Notion mirror now instead of waiting for the next sync.
            try:
                from notion_sync.sync import link_members_to_users

                link_members_to_users()
            except Exception:
                logger.exception("Linking Notion members after email verification failed")
        return Response({"message": "Email confirmed.", "email_verified": True})


class ResendVerificationView(APIView):
    """POST: send the confirmation email again (signed-in users)."""

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        if user.email_verified_at is not None:
            return Response({"message": "Email is already confirmed.", "email_verified": True})
        result = email_codes.send_code(user, VERIFY_EMAIL)
        if result.retry_after is not None:
            return _too_soon(result.retry_after)
        if not result.sent:
            return error_response(
                "The confirmation email could not be sent. Please try again later.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"message": "A new code is on its way.", "email_verified": False})


RESET_REQUESTED_MESSAGE = "If an account uses this email, we've sent it a code."
RESET_CODE_INVALID_MESSAGE = "This code is wrong or has expired. Check the email or ask for a new code."


class PasswordResetRequestView(APIView):
    """POST {email}: email a reset code. Answers the same for unknown addresses."""

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        email = _field(request, "email")
        if not isinstance(email, str) or not email.strip() or len(email) > 254 or "@" not in email:
            return validation_error({"email": ["Enter a valid email address."]})
        user = find_user_by_email(email)
        if user is not None:
            try:
                from .tasks import send_password_reset_code

                send_password_reset_code.delay(str(user.id))
            except Exception:
                logger.exception("Queueing the password reset code failed")
        return Response({"message": RESET_REQUESTED_MESSAGE})


class PasswordResetVerifyView(APIView):
    """POST {email, code}: check the code; returns a reset_token for the next step."""

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        email, code = _field(request, "email"), _field(request, "code")
        if not isinstance(email, str) or not email.strip() or len(email) > 254:
            return validation_error({"email": ["Enter a valid email address."]})
        if not email_codes.is_code_shaped(code):
            return validation_error({"code": ["Enter the 6-digit code from the email."]})
        user = find_user_by_email(email)
        used = email_codes.check_code(user, PASSWORD_RESET, code) if user else None
        if user is None or used is None:
            return bad_request(RESET_CODE_INVALID_MESSAGE)
        return Response({"reset_token": email_codes.make_reset_token(user, used)})


class PasswordResetConfirmView(APIView):
    """POST {reset_token, new_password}: set the new password and sign out everywhere."""

    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        token = _field(request, "reset_token")
        if not isinstance(token, str) or not token or len(token) > 1000:
            return validation_error({"reset_token": ["This field is required."]})
        user = email_codes.user_for_reset_token(token)
        if user is None:
            return bad_request("This reset session has expired. Ask for a new code.")
        serializer = PasswordResetConfirmSerializer(data=request.data or {}, context={"user": user})
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        serializer.save()
        revoke_all_tokens(user)
        LoginLockout.clear(user.email)
        return Response({"message": "Your password has been reset.", **issue_tokens(user)})

def get_user_from_request(request) -> Optional[User]:
    """User for ``Authorization: Bearer <access_token>``, or None.

    None also when the token's session was signed out or the password was
    changed after it was issued (see users.auth_security.user_for_token).
    """
    auth = request.META.get("HTTP_AUTHORIZATION") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    user, payload = user_for_token(token, "access")
    if user is not None:
        try:
            request._flobrain_token_payload = payload
        except AttributeError:
            pass
    return user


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
        "can_create_teams": can_create_teams(user),
        "email_verified": user.email_verified_at is not None,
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
        if getattr(serializer, "email_changed", False):
            email_codes.send_code(user, VERIFY_EMAIL)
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
        # Every session signed in with the old password ends; this one continues
        # with the fresh tokens returned here.
        revoke_all_tokens(user)
        return Response({"message": "Password updated successfully", **issue_tokens(user)})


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
