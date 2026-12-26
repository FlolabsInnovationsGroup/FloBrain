"""Reject request bodies over a size limit while they are being received.

Starlette parses multipart uploads (and JSON) before the route runs, so the
route's own checks come too late to stop a 300 MB upload from being read to disk.
This ASGI middleware stops reading as soon as the body passes the limit.
"""

from app.core.config import settings

JSON_BODY_LIMIT = 256 * 1024


def _limit_for(path: str) -> int:
    if path.rstrip("/").endswith("/audio/transcribe"):
        return settings.MAX_UPLOAD_BYTES + 64 * 1024  # multipart framing
    return JSON_BODY_LIMIT


class _TooLarge(Exception):
    pass


async def _send_413(send):
    body = b'{"detail":"The request body is too large."}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class BodySizeLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = _limit_for(scope.get("path", ""))
        for name, value in scope.get("headers", []):
            if name == b"content-length":
                try:
                    if int(value) > limit:
                        await _send_413(send)
                        return
                except ValueError:
                    await _send_413(send)
                    return

        received = 0
        response_started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _TooLarge()
            return message

        async def tracking_send(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _TooLarge:
            if not response_started:
                await _send_413(send)
