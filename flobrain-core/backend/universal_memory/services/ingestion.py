"""Import intake (S1.3, M3): request fingerprint now; job creation, paste
normalization and dispatch in PR 2 (they need M1's models and ``NormalizedRecord``).
"""
import hashlib
import json


def fingerprint(body: dict) -> str:
    """SHA-256 hex of the validated request body, used with ``Idempotency-Key`` (ADR-006).

    Hash the serializer's ``validated_data``, not the raw bytes, so key order and
    JSON whitespace do not turn an identical replay into a 409.
    """
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
