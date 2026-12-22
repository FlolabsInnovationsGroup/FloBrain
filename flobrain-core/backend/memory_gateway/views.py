"""HTTP API for the memory gateway. The contract is flobrain-mcp/docs/backend-contract.md."""
import logging
import traceback
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, RequestDataTooBig, SuspiciousOperation
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ParseError, UnsupportedMediaType
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_errors import (
    bad_request,
    conflict,
    error_response,
    not_found,
    server_error,
    unauthorized,
    validation_error,
)
from flobrain.api_support import JWTUserRateThrottle, authenticate, parse_bounded_int
from users.models import User

from .auth import GatewayThrottle, resolve_caller
from .importers import (
    ImportFileError,
    MemoryOnlyUploadHandler,
    ParsedItem,
    parse_text,
    read_upload,
)
from .models import (
    MAX_ACTIVE_TOKENS,
    TOKEN_PREFIX_CHARS,
    MemoryAccessToken,
    generate_token,
    hash_token,
    password_mark,
)
from .serializers import (
    SOURCE_HELP,
    AccessTokenCreateSerializer,
    ImportFileSerializer,
    ImportSerializer,
    ImportTextSerializer,
    SearchSerializer,
    is_source,
)
from .services import (
    ArchiveUnavailable,
    OwnerGone,
    fetch_memory,
    import_items,
    list_memories,
    preview_items,
    search_memories,
)

logger = logging.getLogger(__name__)

MAX_OFFSET = 1_000_000_000
# Room for the form fields and boundaries around the file in a multipart body.
MULTIPART_OVERHEAD_BYTES = 64 * 1024


class GatewayBaseView(APIView):
    """One error format, no stored copies, and no exception text in a response or log."""

    # Credentials are resolved by memory_gateway.auth, not by DRF.
    authentication_classes = []
    parser_classes = [JSONParser]
    throttle_classes = [GatewayThrottle]
    throttle_scope = "v2_write"

    def handle_exception(self, exc):
        if isinstance(exc, OwnerGone):
            return unauthorized()
        if isinstance(exc, RequestDataTooBig):  # DATA_UPLOAD_MAX_MEMORY_SIZE, 2.5 MB by default
            response = error_response("The request body is too large.", status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        elif isinstance(exc, (ParseError, SuspiciousOperation)):
            response = bad_request("The request body could not be read.")
        elif isinstance(exc, UnsupportedMediaType):
            response = error_response("Unsupported media type.", exc.status_code)
        elif isinstance(exc, (APIException, Http404, PermissionDenied)):
            return super().handle_exception(exc)
        else:
            # Where it failed, but not the message: it can quote the user's text.
            logger.error(
                "%s failed: %s\n%s",
                type(self).__name__, type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)),
            )
            response = server_error()
        response.exception = True
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


def _read_only_token():
    return error_response(
        "This access token is read-only.", status.HTTP_403_FORBIDDEN, code="read_only_token"
    )


def _bounded_int(values, name, *, default, minimum, maximum):
    """Return (value, None) or (None, 400 response)."""
    value = parse_bounded_int(
        values.get(name), default=default, minimum=minimum, maximum=maximum
    )
    if value is None:
        return None, validation_error({name: ["A valid integer is required."]})
    return value, None


# --- Access tokens (user JWT only) --------------------------------------------


def _token_payload(token):
    def iso(value):
        return value.isoformat() if value else None

    return {
        "id": str(token.id),
        "label": token.label,
        "can_write": token.can_write,
        "token_prefix": token.token_prefix,
        "created_at": iso(token.created_at),
        "expires_at": iso(token.expires_at),
        "last_used_at": iso(token.last_used_at),
    }


class AccessTokenListView(GatewayBaseView):
    """GET lists the user's active tokens; POST creates one and shows it once."""

    throttle_classes = [JWTUserRateThrottle]

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        tokens = MemoryAccessToken.objects.usable_by(user)
        return Response({"results": [_token_payload(token) for token in tokens]})

    def post(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        serializer = AccessTokenCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        data = serializer.validated_data

        plain = generate_token()
        now = timezone.now()
        days = data["expires_in_days"]
        with transaction.atomic():
            # Locks the user row, so that parallel requests can't pass the limit.
            user = User.objects.select_for_update().filter(pk=user.pk).first()
            if not user:
                return unauthorized()
            if MemoryAccessToken.objects.usable_by(user).count() >= MAX_ACTIVE_TOKENS:
                return conflict(
                    f"You can have at most {MAX_ACTIVE_TOKENS} active access tokens. Revoke one first.",
                    code="token_limit",
                )
            token = MemoryAccessToken.objects.create(
                user=user,
                label=data["label"],
                can_write=data["can_write"],
                token_hash=hash_token(plain),
                token_prefix=plain[:TOKEN_PREFIX_CHARS],
                password_mark=password_mark(user),
                created_at=now,
                expires_at=now + timedelta(days=days) if days else None,
            )
        return Response({**_token_payload(token), "token": plain}, status=status.HTTP_201_CREATED)


class AccessTokenDetailView(GatewayBaseView):
    """DELETE revokes a token at once. Revoking it again is harmless."""

    throttle_classes = [JWTUserRateThrottle]

    def delete(self, request, token_id):
        user = authenticate(request)
        if not user:
            return unauthorized()
        tokens = MemoryAccessToken.objects.filter(pk=token_id, user=user)
        if not tokens.exists():
            return not_found()
        tokens.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentAccessTokenView(GatewayBaseView):
    """DELETE revokes the access token that is sent as the bearer. Only that token can do this."""

    def delete(self, request):
        caller = resolve_caller(request)
        if caller is None or caller.token is None:
            return unauthorized()
        MemoryAccessToken.objects.filter(pk=caller.token.pk, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Gateway reads (user JWT or access token) -----------------------------------


class WhoAmIView(GatewayBaseView):
    def get(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        return Response(
            {
                "user_id": caller.owner_id,
                "can_write": caller.can_write,
                "token_id": str(caller.token.id) if caller.token else None,
                "auth": "access_token" if caller.token else "session",
            }
        )


class MemorySearchView(GatewayBaseView):
    """A POST, so that the words people search for stay out of URLs and so out of access logs."""

    throttle_classes = []  # It reads only, and reads are not limited.

    def post(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        serializer = SearchSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        limit, error = _bounded_int(request.data, "limit", default=20, minimum=1, maximum=50)
        if error:
            return error
        query = serializer.validated_data["q"]
        return Response({"results": search_memories(caller.owner_id, query, limit)})


class MemoryListView(GatewayBaseView):
    def get(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        limit, error = _bounded_int(request.query_params, "limit", default=20, minimum=1, maximum=100)
        if error:
            return error
        offset, error = _bounded_int(request.query_params, "offset", default=0, minimum=0, maximum=MAX_OFFSET)
        if error:
            return error
        source = request.query_params.get("source") or None
        if source and not is_source(source):
            return validation_error({"source": [SOURCE_HELP]})
        return Response(list_memories(caller.owner_id, limit, offset, source))


class MemoryDetailView(GatewayBaseView):
    def get(self, request, memory_id):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        try:
            memory = fetch_memory(caller.owner_id, memory_id)
        except ArchiveUnavailable:
            return error_response(
                "This memory's text is archived and can't be read right now. Please try again later.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
                code="archive_unavailable",
            )
        return Response(memory) if memory else not_found()


# --- Gateway imports --------------------------------------------------------------


class MemoryImportView(GatewayBaseView):
    def post(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        if not caller.can_write:
            return _read_only_token()
        serializer = ImportSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        data = serializer.validated_data
        parsed = [ParsedItem(raw) for raw in data["memories"]]
        return Response(import_items(caller.owner_id, data["source"], data["via"], parsed))


class MemoryImportTextView(GatewayBaseView):
    def post(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()
        serializer = ImportTextSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        data = serializer.validated_data
        if not data["dry_run"] and not caller.can_write:
            return _read_only_token()

        items, truncated = parse_text(data["text"])
        if data["dry_run"]:
            return Response({**preview_items(items), "truncated": truncated})
        report = import_items(caller.owner_id, data["source"], "paste", items)
        return Response({**report, "parsed": len(items), "truncated": truncated})


class MemoryImportFileView(GatewayBaseView):
    parser_classes = [MultiPartParser]
    throttle_scope = "v2_upload"

    def post(self, request):
        caller = resolve_caller(request)
        if caller is None:
            return unauthorized()

        max_bytes = settings.MEMORY_IMPORT_MAX_BYTES
        too_large = validation_error(
            {"file": [f"The file is larger than the {max_bytes / (1024 * 1024):g} MB limit."]}
        )
        try:
            body_bytes = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            body_bytes = 0
        if body_bytes > max_bytes + MULTIPART_OVERHEAD_BYTES:
            return too_large
        handler = MemoryOnlyUploadHandler(request._request, max_bytes)
        request._request.upload_handlers = [handler]

        serializer = ImportFileSerializer(data=request.data)
        if handler.too_large:
            return too_large
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        data = serializer.validated_data
        if not data["dry_run"] and not caller.can_write:
            return _read_only_token()

        try:
            upload = read_upload(data["file"].name, data["file"].read())
        except ImportFileError as error:
            return validation_error({"file": [str(error)]})
        extra = {"truncated": upload.truncated, "files": upload.files, "skipped": upload.skipped}
        if data["dry_run"]:
            return Response({**preview_items(upload.items), **extra})
        report = import_items(caller.owner_id, data["source"], "file", upload.items)
        return Response({**report, "parsed": len(upload.items), **extra})
