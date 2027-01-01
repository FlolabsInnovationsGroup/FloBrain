import json
import logging
import os
import urllib.error
import urllib.request
import uuid

from django.conf import settings

from flobrain.outbound import INSECURE_TRANSPORT_MESSAGE, credentials_allowed

from .base import LLMResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _build_multipart(fields: dict[str, str]) -> tuple[bytes, str]:
    """Encode a dict of string fields as multipart/form-data."""
    boundary = uuid.uuid4().hex
    lines: list[str] = []

    for name, value in fields.items():
        lines += [
            f"--{boundary}",
            f'Content-Disposition: form-data; name="{name}"',
            "",
            value,
        ]

    lines.append(f"--{boundary}--")
    body = "\r\n".join(lines).encode("utf-8")

    return body, f"multipart/form-data; boundary={boundary}"


def _extract_base64(data_url: str) -> str:
    if data_url.startswith("data:"):
        comma = data_url.find(",")
        if comma != -1:
            return data_url[comma + 1:]

    return data_url


def _find_latest_image(messages: list[dict]) -> str:
    for msg in reversed(messages):
        if msg.get("role") == "user" and msg.get("image"):
            return _extract_base64(msg["image"])

    return ""


def _format_messages_as_prompt(messages: list[dict]) -> str:
    role_label = {
        "system": "System",
        "user": "User",
        "assistant": "Assistant",
    }

    parts = []

    for msg in messages:
        role = msg.get("role", "")
        content = (msg.get("content") or "").strip()
        has_image = bool(msg.get("image"))
        label = role_label.get(role, role.capitalize())

        if content and has_image:
            parts.append(f"{label}: {content} [image attached]")
        elif content:
            parts.append(f"{label}: {content}")
        elif has_image:
            parts.append(f"{label}: [image attached]")

    return "\n\n".join(parts)


def _get_error_code(error: urllib.error.HTTPError) -> str | None:
    """Extract an error code from an HTTP error response safely."""
    try:
        response_body = error.read().decode("utf-8")
        error_data = json.loads(response_body)
    except (UnicodeDecodeError, json.JSONDecodeError, OSError):
        return None

    if not isinstance(error_data, dict):
        return None

    code = error_data.get("code") or error_data.get("error_code")

    if isinstance(code, str):
        return code

    nested_error = error_data.get("error")

    if isinstance(nested_error, dict):
        code = nested_error.get("code") or nested_error.get("error_code")
        if isinstance(code, str):
            return code

    return None


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class InsecureTransportError(RuntimeError):
    """A credential would have been sent over plain HTTP."""


class MultimodalServiceError(RuntimeError):
    """Raised when the multimodal AI service cannot return a valid response."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _do_request(
    url: str,
    body: bytes,
    content_type: str,
    headers: dict,
    timeout: int,
) -> dict:
    """Execute an HTTP POST and return the parsed JSON body.

    Refuses to send requests over plain HTTP unless the destination is
    explicitly permitted by credentials_allowed().
    """
    if not credentials_allowed(url):
        raise InsecureTransportError(INSECURE_TRANSPORT_MESSAGE)

    all_headers = {
        "Content-Type": content_type,
        **headers,
    }

    req = urllib.request.Request(
        url,
        data=body,
        headers=all_headers,
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


# ---------------------------------------------------------------------------
# Multimodal adapter
# ---------------------------------------------------------------------------

class MultimodalLLMAdapter:
    """
    Calls the deployed multimodal AI service.

    When USE_CREDENTIALED_LLM is False (default), it calls the legacy
    /process endpoint.

    When True, it calls /provider/invoke with a signed request token.

    If a user has an active customer credential, that credential is used
    instead of the platform credential.
    """

    def __init__(self) -> None:
        base_url = getattr(settings, "MULTIMODAL_SERVICE_URL", None) or os.environ.get(
            "MULTIMODAL_SERVICE_URL", ""
        )

        self._base_url = base_url.rstrip("/")

        self._timeout = int(
            getattr(settings, "MULTIMODAL_SERVICE_TIMEOUT", 0)
            or os.environ.get("MULTIMODAL_SERVICE_TIMEOUT", "60")
        )

        self._use_credentialed = bool(
            getattr(settings, "USE_CREDENTIALED_LLM", False)
            or os.environ.get("USE_CREDENTIALED_LLM", "")
        )

    def generate(
        self,
        messages: list[dict],
        model: str | None = None,
        user=None,
    ) -> LLMResult:

        if not self._base_url:
            logger.error("MULTIMODAL_SERVICE_URL is not configured")
            raise MultimodalServiceError(
                "The AI service is not configured.",
                status_code=503,
            )

        # Prefer the user's active customer key when one exists.
        customer_credential = None

        if user is not None:
            from keys.models import ProviderCredential

            customer_credentials = (
                ProviderCredential.objects.filter(
                    user=user,
                    source=ProviderCredential.SOURCE_CUSTOMER,
                    provider=ProviderCredential.PROVIDER_OPENAI,
                )
                .prefetch_related("versions")
                .order_by("-created_at")
            )

            for credential in customer_credentials:
                if credential.active_version():
                    customer_credential = credential
                    break

        # Customer credentials always use the credentialed endpoint.
        # If this request fails, the exception is propagated. There is
        # deliberately no fallback to a platform or legacy credential.
        if customer_credential is not None:
            return self._generate_credentialed(
                messages,
                model,
                credential=customer_credential,
            )

        # Use the platform credential only when credentialed mode is enabled.
        if self._use_credentialed:
            return self._generate_credentialed(messages, model)

        # Legacy path.
        return self._generate_legacy(messages, model)

    # -----------------------------------------------------------------------
    # Legacy path: POST /process
    # -----------------------------------------------------------------------

    def _generate_legacy(
        self,
        messages: list[dict],
        model: str | None,
    ) -> LLMResult:

        text_input = _format_messages_as_prompt(messages)
        url = f"{self._base_url}/process"

        if not self._api_key_configured():
            logger.error("MULTIMODAL_API_KEY is not configured")

            raise MultimodalServiceError(
                "The AI service authentication is not configured.",
                status_code=503,
            )

        fields: dict[str, str] = {
            "text_input": text_input,
        }

        body, content_type = _build_multipart(fields)

        api_key = self._get_api_key()

        headers: dict[str, str] = {
            "Authorization": f"Bearer {api_key}",
        }

        try:
            data = _do_request(
                url,
                body,
                content_type,
                headers,
                self._timeout,
            )

        except InsecureTransportError as exc:
            logger.error(
                "Refusing insecure multimodal connection to %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service connection is not secure.",
                status_code=503,
            ) from exc

        except urllib.error.HTTPError as exc:
            logger.error(
                "Multimodal service HTTP %s at %s",
                exc.code,
                url,
            )

            raise MultimodalServiceError(
                "The multimodal service returned an error.",
                status_code=502,
            ) from exc

        except urllib.error.URLError as exc:
            logger.error(
                "Multimodal service unreachable at %s: %s",
                url,
                getattr(exc, "reason", "unknown error"),
            )

            raise MultimodalServiceError(
                "The multimodal service is unavailable.",
                status_code=503,
            ) from exc

        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error(
                "Invalid response from multimodal service at %s",
                url,
            )

            raise MultimodalServiceError(
                "The multimodal service returned an invalid response.",
                status_code=502,
            ) from exc

        if not isinstance(data, dict):
            logger.error(
                "Invalid response structure from multimodal service at %s",
                url,
            )

            raise MultimodalServiceError(
                "The multimodal service returned an invalid response.",
                status_code=502,
            )

        generated_response = data.get("result")

        if not isinstance(generated_response, str) or not generated_response.strip():
            logger.error(
                "Multimodal service returned an empty response at %s",
                url,
            )

            raise MultimodalServiceError(
                "The multimodal service returned an empty response.",
                status_code=502,
            )

        try:
            total_tokens = int(data.get("total_tokens") or 0)
        except (TypeError, ValueError) as exc:
            logger.error(
                "Invalid token usage in multimodal response at %s",
                url,
            )

            raise MultimodalServiceError(
                "The multimodal service returned an invalid response.",
                status_code=502,
            ) from exc

        return LLMResult(
            generated_response=generated_response.strip(),
            model=data.get("model") or model or "unknown",
            file_type=data.get("file_type") or "text",
            total_tokens=total_tokens,
        )

    def _get_api_key(self) -> str:
        return (
            getattr(settings, "MULTIMODAL_API_KEY", "")
            or os.environ.get("MULTIMODAL_API_KEY", "")
        )

    def _api_key_configured(self) -> bool:
        return bool(self._get_api_key())

    # -----------------------------------------------------------------------
    # Credentialed path: POST /provider/invoke
    # -----------------------------------------------------------------------

    def _generate_credentialed(
        self,
        messages: list[dict],
        model: str | None,
        credential=None,
    ) -> LLMResult:
        """
        Calls POST /provider/invoke with a signed request token.

        The multimodal service verifies the token, fetches the key from
        the credential endpoint, and calls the provider.

        Customer-key failures are propagated without platform-key fallback.
        """
        from keys.token_service import issue_token
        from keys.models import ProviderCredential

        # Use the supplied customer credential, or resolve the platform one.
        if credential is None:
            cred = (
                ProviderCredential.objects.filter(
                    source=ProviderCredential.SOURCE_PLATFORM,
                    provider=ProviderCredential.PROVIDER_OPENAI,
                )
                .prefetch_related("versions")
                .first()
            )
        else:
            cred = credential

        if not cred:
            logger.error("No platform OpenAI credential configured")
            raise MultimodalServiceError(
                "The AI provider is not configured.",
                status_code=503,
            )

        active = cred.active_version()

        if not active:
            logger.error(
                "Credential %s has no active version",
                cred.id,
            )
            raise MultimodalServiceError(
                "The AI provider credential is not active.",
                status_code=503,
            )

        resolved_model = model or "gpt-6-luna"

        permitted_targets = active.permitted_targets or []

        targets = [
            target
            for target in permitted_targets
            if isinstance(target, dict)
            and target.get("operation") == "generate_text"
            and target.get("model") == resolved_model
        ]

        # Never create a target that the credential does not permit.
        if not targets:
            logger.warning(
                "Model %s is not permitted for credential %s",
                resolved_model,
                cred.id,
            )
            raise MultimodalServiceError(
                "The requested AI model is not permitted for this API key.",
                status_code=403,
            )

        try:
            token = issue_token(
                scope_id=cred.scope_id,
                credential_ref=str(cred.id),
                credential_version=active.version,
                credential_source=cred.source,
                provider=cred.provider,
                kind="invoke",
                targets=targets,
            )

        except RuntimeError as exc:
            logger.error("Token issue failed")

            raise MultimodalServiceError(
                "The AI provider is not configured.",
                status_code=503,
            ) from exc

        url = f"{self._base_url}/provider/invoke"

        payload_json = json.dumps(
            {
                "text": _format_messages_as_prompt(messages),
                "generation_model": resolved_model,
            }
        ).encode("utf-8")

        try:
            data = _do_request(
                url,
                payload_json,
                "application/json",
                {
                    "Authorization": f"Bearer {token}",
                },
                self._timeout,
            )

        except InsecureTransportError as exc:
            logger.error(
                "Refusing insecure credentialed connection to %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service connection is not secure.",
                status_code=503,
            ) from exc

        except urllib.error.HTTPError as exc:
            error_code = _get_error_code(exc)

            logger.error(
                "Credentialed multimodal HTTP %s at %s; error_code=%s",
                exc.code,
                url,
                error_code,
            )

            if exc.code == 403 and error_code == "CREDENTIAL_REJECTED":
                raise MultimodalServiceError(
                    "Your API key was rejected.",
                    status_code=403,
                ) from exc

            raise MultimodalServiceError(
                "The AI service returned an error.",
                status_code=502,
            ) from exc

        except urllib.error.URLError as exc:
            logger.error(
                "Credentialed multimodal service unreachable at %s: %s",
                url,
                getattr(exc, "reason", "unknown error"),
            )

            raise MultimodalServiceError(
                "The AI service is unavailable.",
                status_code=503,
            ) from exc

        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error(
                "Invalid credentialed multimodal response at %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service returned an invalid response.",
                status_code=502,
            ) from exc

        if not isinstance(data, dict):
            logger.error(
                "Invalid credentialed multimodal response structure at %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service returned an invalid response.",
                status_code=502,
            )

        generated_response = data.get("result")

        if not isinstance(generated_response, str) or not generated_response.strip():
            logger.error(
                "Credentialed multimodal service returned an empty response at %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service returned an invalid response.",
                status_code=502,
            )

        try:
            total_tokens = int(data.get("total_tokens") or 0)
            prompt_tokens = int(data.get("prompt_tokens") or 0)
            completion_tokens = int(data.get("completion_tokens") or 0)

        except (TypeError, ValueError) as exc:
            logger.error(
                "Invalid token usage in credentialed multimodal response at %s",
                url,
            )

            raise MultimodalServiceError(
                "The AI service returned invalid token usage.",
                status_code=502,
            ) from exc

        return LLMResult(
            generated_response=generated_response.strip(),
            model=data.get("model") or resolved_model,
            file_type=data.get("file_type") or "text",
            total_tokens=total_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            provider_request_id=data.get("provider_request_id"),
            credential_source=cred.source,
        )