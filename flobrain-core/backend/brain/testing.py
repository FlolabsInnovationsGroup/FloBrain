
"""Shared helpers that keep chat tests away from the real multimodal service."""

import email.parser
import email.policy
import json
from contextlib import ExitStack, contextmanager
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.test import override_settings

from flobrain.outbound import credentials_allowed

# Loopback is always allowed over http, so the fake is reached whatever the
# environment configures (CI uses a private 10.x address, which is refused).
FAKE_MULTIMODAL_URL = "http://127.0.0.1:9"


def _parse_multipart(body: bytes, content_type: str) -> dict[str, str]:
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8") + body
    )
    return {
        part.get_param("name", header="content-disposition"): part.get_content()
        for part in message.iter_parts()
    }


@contextmanager
def capture_multimodal_requests(
    result: str = "Synthetic assistant reply.",
    model: str = "fake-model",
    file_type: str = "text",
    total_tokens: int = 0,
):
    """Patch adapter urlopen and record request details without calling the real service.

    Yields one dict per call containing URL, headers, timeout, and multipart fields.
    """
    captured: list[dict] = []

    def fake_urlopen(req, timeout=None):
        captured.append(
            {
                "url": req.full_url,
                "headers": dict(req.header_items()),
                "timeout": timeout,
                **_parse_multipart(req.data, req.get_header("Content-type")),
            }
        )
        response = MagicMock()
        response.read.return_value = json.dumps(
            {
                "result": result,
                "model": model,
                "file_type": file_type,
                "total_tokens": total_tokens,
            }
        ).encode("utf-8")
        response.__enter__.return_value = response
        return response

    with ExitStack() as stack:
        configured = getattr(settings, "MULTIMODAL_SERVICE_URL", "") or ""
        if not configured or not credentials_allowed(configured):
            # Keep a URL a test set on purpose (e.g. localhost); replace only one
            # the adapter would refuse, so the request reaches the fake below.
            stack.enter_context(override_settings(MULTIMODAL_SERVICE_URL=FAKE_MULTIMODAL_URL))
        stack.enter_context(
            patch("brain.llm.multimodal_adapter.urllib.request.urlopen", side_effect=fake_urlopen)
        )
        yield captured
