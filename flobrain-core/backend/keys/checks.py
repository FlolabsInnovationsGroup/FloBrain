"""System check: warn at startup when provider-key encryption is not configured."""
from django.core.checks import Warning, register

from .crypto import _get_encryption_key


@register()
def credential_encryption_key_check(app_configs, **kwargs):
    try:
        _get_encryption_key()
    except (RuntimeError, ValueError) as exc:
        return [
            Warning(
                f"Users cannot save personal API keys: {exc}.",
                hint=(
                    "Set CREDENTIAL_ENCRYPTION_KEY to a base64url-encoded 32-byte key. Generate one with: "
                    "python -c \"import secrets, base64; "
                    "print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())\""
                ),
                id="keys.W001",
            )
        ]
    return []


@register()
def multimodal_transport_check(app_configs, **kwargs):
    from django.conf import settings

    from flobrain.outbound import credentials_allowed

    url = getattr(settings, "MULTIMODAL_SERVICE_URL", "")
    sends_secrets = bool(getattr(settings, "MULTIMODAL_API_KEY", "")) or bool(
        getattr(settings, "USE_CREDENTIALED_LLM", False)
    )
    if url and sends_secrets and not credentials_allowed(url):
        return [
            Warning(
                "AI chat calls will be refused: MULTIMODAL_SERVICE_URL uses plain http, "
                "so the API key / request tokens would be sent unencrypted.",
                hint=(
                    "Put the multimodal service behind https, or set MULTIMODAL_ALLOW_HTTP=True "
                    "only if the URL is on a private network (VPC-internal address)."
                ),
                id="keys.W002",
            )
        ]
    return []
