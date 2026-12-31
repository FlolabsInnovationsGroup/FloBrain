"""Client for the AI service's memory routes (seat M4's ``/memory/extract``, multi-modal-perception #44).

The service key goes only over https or loopback (``flobrain.outbound.credentials_allowed``).
Errors carry a code from a fixed list and whether to try again, never the service's text.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from django.conf import settings

from flobrain.outbound import credentials_allowed

# M4's error codes (docs/memory/README.md); anything else counts as "unavailable".
KNOWN_CODES = frozenset({
    "not_allowed", "too_large", "invalid_request", "invalid_output", "model_unavailable", "not_configured",
})
RETRYABLE_CODES = frozenset({"model_unavailable", "unavailable"})


class AIServiceError(Exception):
    def __init__(self, code: str, *, retryable: bool, status: int | None = None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.status = status


def _record(record) -> dict:
    return {
        "record_id": record.record_id,
        "provider": record.provider,
        "messages": [
            {"message_id": message.message_id, "role": message.role, "text": message.text}
            for message in record.messages
        ],
    }


def _post(url: str, body: bytes, headers: dict, timeout: int) -> dict:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _http_error(exc: urllib.error.HTTPError) -> AIServiceError:
    try:
        code = json.loads(exc.read().decode("utf-8")).get("code")
    except (ValueError, AttributeError, OSError):
        code = None
    if exc.code == 401:  # M4's key check answers without a code: our key is wrong
        code = "not_configured"
    code = code if code in KNOWN_CODES else "unavailable"
    return AIServiceError(code, retryable=code in RETRYABLE_CODES, status=exc.code)


def _call(path: str, body: dict, timeout: float) -> dict:
    base, key = settings.MULTIMODAL_SERVICE_URL, settings.MULTIMODAL_API_KEY
    if not base or not key:
        raise AIServiceError("not_configured", retryable=False)
    url = f"{base}{path}"
    if not credentials_allowed(url):
        raise AIServiceError("insecure_transport", retryable=False)
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    try:
        answer = _post(url, json.dumps(body).encode("utf-8"), headers, timeout)
    except urllib.error.HTTPError as exc:
        raise _http_error(exc) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AIServiceError("unavailable", retryable=True) from None
    except ValueError:
        raise AIServiceError("invalid_output", retryable=False) from None
    if not isinstance(answer, dict):
        raise AIServiceError("invalid_output", retryable=False)
    return answer


def extract(records, *, policy: dict, spaces: list[dict] | None = None) -> dict:
    """``POST /memory/extract``. ``spaces=None`` lets M4 use its seven starter spaces."""
    body = {"records": [_record(record) for record in records], "policy": policy}
    if spaces is not None:
        body["spaces"] = spaces
    answer = _call("/memory/extract", body, settings.UM_EXTRACTION_TIMEOUT_S)
    if not isinstance(answer.get("drafts", []), list):
        raise AIServiceError("invalid_output", retryable=False)
    return answer


def rank(question: str, items: list[dict]) -> dict:
    """``POST /memory/rank``: ``items`` are ``{key, text, may_leave}``, already permission-checked, in search
    order. M4 answers 200 with ``fallback`` when its model fails; ``keys`` is then the order sent."""
    answer = _call("/memory/rank", {"question": question, "items": items}, settings.RETRIEVAL_RERANK_TIMEOUT_S)
    if not isinstance(answer.get("keys"), list):
        raise AIServiceError("invalid_output", retryable=False)
    return answer
