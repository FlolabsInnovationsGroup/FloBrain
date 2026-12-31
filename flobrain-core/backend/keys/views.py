import json
import hmac
import logging
import os
import urllib.error
import urllib.request

import jwt
from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from users.views import get_user_from_request

from .crypto import decrypt_key, encrypt_key
from .models import (
    CredentialValidation,
    CredentialVersion,
    ProviderCredential,
    TokenReplayGuard,
)
from .serializers import (
    CredentialResolveSerializer,
    UserKeyCreateSerializer,
    UserKeyListSerializer,
    UserKeyUpdateSerializer,
)
from . import token_service
from flobrain.api_errors import (
    conflict,
    error_response,
    forbidden,
    not_found,
    unauthorized,
    validation_error,
)

from flobrain.outbound import credentials_allowed

logger = logging.getLogger(__name__)


def _multimodal_authenticated(request) -> bool:
    """Check the caller is the multimodal service using the shared service secret."""
    secret = getattr(settings, "MULTIMODAL_SERVICE_SECRET", "") or os.environ.get(
        "MULTIMODAL_SERVICE_SECRET", ""
    )
    if not secret:
        logger.warning(
            "MULTIMODAL_SERVICE_SECRET not configured; internal endpoints refuse every call"
        )
        return False

    auth = request.META.get("HTTP_AUTHORIZATION", "")
    return hmac.compare_digest(auth.encode(), f"Bearer {secret}".encode())


def _internal_error(message, status_code):
    """Errors for the service-to-service endpoints (JWKS, credential resolve)."""
    return Response(
        {"error": message, "detail": message},
        status=status_code,
    )


class JWKSView(APIView):
    """
    GET /internal/jwks/

    Returns the backend's public signing key for multimodal to verify request tokens.
    Protected by the same MULTIMODAL_SERVICE_SECRET.
    """

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        if not _multimodal_authenticated(request):
            return _internal_error("Access denied.", status.HTTP_403_FORBIDDEN)

        try:
            return Response(token_service.get_jwks())
        except RuntimeError as exc:
            logger.error("JWKS unavailable: %s", exc)
            return _internal_error(
                "Service unavailable.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class CredentialResolveView(APIView):
    """
    POST /internal/credentials/resolve

    Called by the multimodal service. Verifies the request token, checks the
    credential state and version, marks the JTI as used, and returns the
    decrypted key for that one request. Each JTI is accepted exactly once.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        if not _multimodal_authenticated(request):
            return _internal_error("Access denied.", status.HTTP_403_FORBIDDEN)

        raw_token = request.data.get("context_token", "")
        if not raw_token:
            return _internal_error("Access denied.", status.HTTP_403_FORBIDDEN)

        try:
            payload = token_service.decode_token(raw_token)
        except jwt.InvalidTokenError as exc:
            logger.warning(
                "Credential resolve: invalid token — %s",
                type(exc).__name__,
            )
            return _internal_error("Access denied.", status.HTTP_403_FORBIDDEN)

        jti = payload.get("jti", "")
        kind = payload.get("kind", "")
        binding = payload.get("binding", {})

        credential_ref = binding.get("credential_ref", "")
        credential_version = binding.get("credential_version")
        credential_source = binding.get("credential_source", "")

        if not all(
            [
                jti,
                kind,
                credential_ref,
                credential_version is not None,
                credential_source,
            ]
        ):
            return _internal_error("Access denied.", status.HTTP_403_FORBIDDEN)

        try:
            with transaction.atomic():
                try:
                    exp_ts = payload.get("exp", 0)
                    exp_dt = timezone.datetime.fromtimestamp(
                        exp_ts,
                        tz=timezone.utc,
                    )
                    TokenReplayGuard.objects.create(
                        jti=jti,
                        kind=kind,
                        expires_at=exp_dt,
                    )
                except Exception:
                    logger.warning(
                        "Credential resolve: replayed JTI %s kind=%s",
                        jti,
                        kind,
                    )
                    return _internal_error(
                        "Access denied.",
                        status.HTTP_403_FORBIDDEN,
                    )

                try:
                    cred = ProviderCredential.objects.get(id=credential_ref)
                except (ProviderCredential.DoesNotExist, Exception):
                    return _internal_error(
                        "Access denied.",
                        status.HTTP_403_FORBIDDEN,
                    )

                if cred.source != credential_source:
                    return _internal_error(
                        "Access denied.",
                        status.HTTP_403_FORBIDDEN,
                    )

                try:
                    version_obj = CredentialVersion.objects.get(
                        credential=cred,
                        version=credential_version,
                    )
                except CredentialVersion.DoesNotExist:
                    return _internal_error(
                        "Credential unavailable.",
                        status.HTTP_409_CONFLICT,
                    )

                if kind == "invoke" and version_obj.state != CredentialVersion.STATE_ACTIVE:
                    return _internal_error(
                        "Credential unavailable.",
                        status.HTTP_409_CONFLICT,
                    )

                if kind == "validate" and version_obj.state not in (
                    CredentialVersion.STATE_ACTIVE,
                    CredentialVersion.STATE_PENDING,
                ):
                    return _internal_error(
                        "Credential unavailable.",
                        status.HTTP_409_CONFLICT,
                    )

                if kind == "invoke":
                    current = cred.active_version()
                    if current is None or current.version != version_obj.version:
                        return _internal_error(
                            "Credential unavailable.",
                            status.HTTP_409_CONFLICT,
                        )

                decrypted_key = decrypt_key(version_obj.encrypted_key)

        except Exception as exc:
            logger.error("Credential resolve: storage error — %s", exc)
            return _internal_error(
                "Service unavailable.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        logger.info(
            "Credential resolve: jti=%s kind=%s credential=%s version=%s",
            jti,
            kind,
            credential_ref,
            credential_version,
        )

        return Response(
            {
                "binding": binding,
                "state": version_obj.state,
                "permitted_targets": version_obj.permitted_targets,
                "key": decrypted_key,
            },
            headers={"Cache-Control": "no-store"},
        )


class UserKeyListCreateView(APIView):
    """
    GET  /api/keys/ — list the requesting user's provider credentials
    POST /api/keys/ — submit a new provider API key
    """

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        creds = _live_user_credentials(user).order_by("-created_at")
        serializer = UserKeyListSerializer(creds, many=True)
        return Response(serializer.data)

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        serializer = UserKeyCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_key = serializer.validated_data["api_key"]
        provider = serializer.validated_data["provider"]
        label = serializer.validated_data.get("label", "")

        targets = serializer.validated_data.get(
            "permitted_targets",
            _default_targets(provider),
        )

        try:
            encrypted = encrypt_key(raw_key)
        except (RuntimeError, ValueError) as exc:
            logger.error(
                "Cannot store provider key: %s",
                type(exc).__name__,
            )
            return Response(
                {
                    "detail": (
                        "Storing API keys is not configured on this server."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        with transaction.atomic():
            cred = ProviderCredential.objects.create(
                user=user,
                scope_id=str(user.id),
                provider=provider,
                source=ProviderCredential.SOURCE_CUSTOMER,
                label=label,
            )

            version_obj = CredentialVersion.objects.create(
                credential=cred,
                version=1,
                encrypted_key=encrypted,
                state=CredentialVersion.STATE_PENDING,
                permitted_targets=targets,
            )

        return Response(
            {
                "id": str(cred.id),
                "provider": cred.provider,
                "source": cred.source,
                "label": cred.label,
                "version": version_obj.version,
                "state": version_obj.state,
                "scope_id": cred.scope_id,
            },
            status=status.HTTP_201_CREATED,
        )


def _live_user_credentials(user):
    """Return the user's own keys that are not soft-deleted."""
    live_version = CredentialVersion.objects.filter(
        credential=OuterRef("pk")
    ).exclude(
        state=CredentialVersion.STATE_DELETED
    )

    return ProviderCredential.objects.filter(
        Exists(live_version),
        user=user,
        source=ProviderCredential.SOURCE_CUSTOMER,
    )


class UserKeyDetailView(APIView):
    """
    PATCH  /api/keys/{credential_id}/ — rename a user's key
    DELETE /api/keys/{credential_id}/ — disable and soft-delete a user's key
    """

    def patch(self, request, credential_id):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        cred = _live_user_credentials(user).filter(
            id=credential_id
        ).first()

        if cred is None:
            return not_found()

        serializer = UserKeyUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)

        cred.label = serializer.validated_data["label"]
        cred.save(update_fields=["label", "updated_at"])

        return Response(UserKeyListSerializer(cred).data)

    def delete(self, request, credential_id):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        try:
            cred = ProviderCredential.objects.get(
                id=credential_id,
                user=user,
                source=ProviderCredential.SOURCE_CUSTOMER,
            )
        except ProviderCredential.DoesNotExist:
            return not_found()

        now = timezone.now()

        CredentialVersion.objects.filter(
            credential=cred
        ).exclude(
            state=CredentialVersion.STATE_DELETED
        ).update(
            state=CredentialVersion.STATE_DELETED,
            disabled_at=now,
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


class UserKeyValidateView(APIView):
    """
    POST /api/keys/{credential_id}/validate/

    Validates the user's pending credential against the provider.
    Issues a validate-kind JWT and calls the multimodal provider validation
    endpoint with the required generate_text model target.
    """

    def post(self, request, credential_id):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        try:
            cred = ProviderCredential.objects.get(
                id=credential_id,
                user=user,
                source=ProviderCredential.SOURCE_CUSTOMER,
            )
        except ProviderCredential.DoesNotExist:
            return not_found()

        version_obj = (
            CredentialVersion.objects
            .filter(credential=cred)
            .exclude(state=CredentialVersion.STATE_DELETED)
            .order_by("-version")
            .first()
        )

        if not version_obj:
            return conflict("No credential version available.")

        if version_obj.state not in (
            CredentialVersion.STATE_PENDING,
            CredentialVersion.STATE_ACTIVE,
        ):
            return conflict("Credential is not in a validatable state.")

        validation_targets = [
            {
                "operation": "generate_text",
                "model": "gpt-6-luna",
            }
        ]

        try:
            token = token_service.issue_token(
                scope_id=cred.scope_id,
                credential_ref=str(cred.id),
                credential_version=version_obj.version,
                credential_source=cred.source,
                provider=cred.provider,
                kind="validate",
                targets=validation_targets,
            )
        except RuntimeError as exc:
            logger.error(
                "Validate token issue failed for credential %s: %s",
                credential_id,
                exc,
            )
            return error_response(
                "Service configuration error.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        base_url = (
            getattr(settings, "MULTIMODAL_SERVICE_URL", "")
            or os.environ.get("MULTIMODAL_SERVICE_URL", "")
        ).rstrip("/")

        if not base_url:
            return error_response(
                "Multimodal service not configured.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not credentials_allowed(base_url):
            logger.error(
                "Refusing to send a validate token over plain HTTP "
                "to the multimodal service"
            )
            return error_response(
                "Multimodal service not configured.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        url = f"{base_url}/provider/validate"

        payload_bytes = json.dumps(
            {
                "operation": "generate_text",
                "model": "gpt-6-luna",
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            },
            method="POST",
        )

        timeout = int(
            getattr(settings, "MULTIMODAL_SERVICE_TIMEOUT", 0)
            or os.environ.get("MULTIMODAL_SERVICE_TIMEOUT", "60")
        )

        val_status = CredentialValidation.STATUS_INDETERMINATE
        reason_code = ""
        provider_request_id = None

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result_data = json.loads(resp.read().decode("utf-8"))

            val_status = result_data.get(
                "status",
                CredentialValidation.STATUS_INDETERMINATE,
            )
            reason_code = result_data.get("reason_code") or ""
            provider_request_id = result_data.get("provider_request_id")

        except urllib.error.HTTPError as exc:
            reason_code = f"http_{exc.code}"

        except urllib.error.URLError:
            reason_code = "service_unavailable"
            return error_response(
                "Validation service unavailable.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
                code=reason_code,
            )

        with transaction.atomic():
            CredentialValidation.objects.create(
                credential_version=version_obj,
                status=val_status,
                reason_code=reason_code,
                provider_request_id=provider_request_id or "",
                checked_at=timezone.now(),
            )

            if (
                val_status == CredentialValidation.STATUS_VALID
                and version_obj.state == CredentialVersion.STATE_PENDING
            ):
                latest = (
                    CredentialVersion.objects
                    .filter(credential=cred)
                    .exclude(state=CredentialVersion.STATE_DELETED)
                    .order_by("-version")
                    .first()
                )

                if latest and latest.pk == version_obj.pk:
                    version_obj.state = CredentialVersion.STATE_ACTIVE
                    version_obj.activated_at = timezone.now()
                    version_obj.save(
                        update_fields=["state", "activated_at"]
                    )

        return Response(
            {
                "status": val_status,
                "reason_code": reason_code,
                "version": version_obj.version,
                "state": version_obj.state,
            }
        )


def _default_targets(provider: str) -> list[dict]:
    """Default targets allowed for newly submitted customer API keys."""
    if provider == ProviderCredential.PROVIDER_OPENAI:
        return [
            {
                "operation": "generate_text",
                "model": "gpt-6-luna",
            }
        ]
    return []