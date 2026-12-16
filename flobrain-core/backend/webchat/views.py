import logging

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from brain.llm import get_llm_adapter

from .models import WebChatChannel

logger = logging.getLogger(__name__)

_DEFAULT_SYSTEM_PROMPT = "You are a helpful AI assistant."
_MAX_MESSAGE_LENGTH = 2000


def _cors_headers(response, allowed_origin: str) -> None:
    response["Access-Control-Allow-Origin"] = allowed_origin
    response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    response["Access-Control-Allow-Headers"] = "Content-Type"
    response["Access-Control-Max-Age"] = "600"


def _resolve_channel(site_key):
    """Return (channel, error_response) pair. One of the two is always None."""
    try:
        return WebChatChannel.objects.get(site_key=site_key, is_active=True), None
    except WebChatChannel.DoesNotExist:
        return None, Response({"error": "Channel not found"}, status=status.HTTP_404_NOT_FOUND)


def _check_origin(channel: WebChatChannel, request) -> str | None:
    """Return the matched allowed origin, or None if the request origin is blocked."""
    origin = request.META.get("HTTP_ORIGIN", "")
    if not origin:
        # Non-browser callers (server-to-server, curl, etc.) have no Origin header.
        # Allow them through — the site_key provides enough access control.
        return "*"
    if origin in (channel.allowed_origins or []):
        return origin
    return None


class PublicChatView(APIView):
    """
    POST /api/v2/public/chat/<site_key>/messages

    Accepts a plain-text message from an authorised external website and
    returns an AI reply.  No user authentication is required; access is
    controlled by the site_key in the URL and the caller's Origin header.

    Request body (JSON):
        { "message": "Take me to Mars" }

    Response (200):
        { "reply": "...", "channel": "<channel name>" }

    The view handles its own per-channel CORS so that the global
    CORS_ALLOWED_ORIGINS setting does not need to be widened.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def options(self, request, site_key):
        """Handle browser CORS preflight."""
        channel, err = _resolve_channel(site_key)
        if err:
            return err
        allowed_origin = _check_origin(channel, request)
        if allowed_origin is None:
            return Response(
                {"error": "Origin not permitted for this channel"},
                status=status.HTTP_403_FORBIDDEN,
            )
        response = Response(status=status.HTTP_200_OK)
        _cors_headers(response, allowed_origin)
        return response

    def post(self, request, site_key):
        channel, err = _resolve_channel(site_key)
        if err:
            return err

        allowed_origin = _check_origin(channel, request)
        if allowed_origin is None:
            return Response(
                {"error": "Origin not permitted for this channel"},
                status=status.HTTP_403_FORBIDDEN,
            )

        message = (request.data.get("message") or "").strip()
        if not message:
            resp = Response(
                {"error": "Validation failed", "details": "message is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
            _cors_headers(resp, allowed_origin)
            return resp

        if len(message) > _MAX_MESSAGE_LENGTH:
            resp = Response(
                {
                    "error": "Validation failed",
                    "details": f"message must be {_MAX_MESSAGE_LENGTH} characters or fewer",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
            _cors_headers(resp, allowed_origin)
            return resp

        system_prompt = channel.system_prompt.strip() or _DEFAULT_SYSTEM_PROMPT
        llm_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ]

        try:
            result = get_llm_adapter().generate(llm_messages)
        except Exception:
            logger.exception("LLM call failed for webchat channel %s", channel.site_key)
            resp = Response(
                {"error": "AI service temporarily unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
            _cors_headers(resp, allowed_origin)
            return resp

        resp = Response(
            {"reply": result.generated_response, "channel": channel.name},
            status=status.HTTP_200_OK,
        )
        _cors_headers(resp, allowed_origin)
        return resp
