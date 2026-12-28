"""System check: warn at startup when provider-key encryption is not configured."""
from django.core.checks import Error, Warning, register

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
    if not url:
        if getattr(settings, "DEBUG", False):
            return []
        # Error, not Warning: `manage.py migrate` (run on every deploy) stops here.
        return [
            Error(
                "MULTIMODAL_SERVICE_URL is not set, so AI chat cannot work.",
                hint="Set it to the multimodal service's https address.",
                id="keys.E003",
            )
        ]
    if not credentials_allowed(url):
        return [
            Warning(
                "AI chat calls will be refused: MULTIMODAL_SERVICE_URL uses plain http, "
                "so prompts and the API key / request tokens would be sent unencrypted.",
                hint=(
                    "Put the multimodal service behind https, or set MULTIMODAL_ALLOW_HTTP=True "
                    "only if the URL is on a private network (VPC-internal address)."
                ),
                id="keys.W002",
            )
        ]
    return []
