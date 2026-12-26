"""Security behaviour of the cloud service (security report findings 1-3)."""

import base64
import os

os.environ.setdefault("SERVICE_API_KEY", "test-service-key")
os.environ.pop("OPENAI_API_KEY", None)
os.environ.pop("ELEVENLABS_API_KEY", None)

from unittest import mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import limiter
from main import app

KEY = {"Authorization": "Bearer test-service-key"}
client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    limiter.reset()
    settings.SERVICE_API_KEY = "test-service-key"
    yield


@pytest.fixture
def fake_llm():
    with mock.patch(
        "app.services.llm.generate_response", return_value="hello"
    ) as llm, mock.patch(
        "app.services.synthesis.synthesize_speech", return_value=None
    ) as tts:
        yield llm, tts


def test_read_main():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Caipo Backend"}


def test_chat_requires_api_key(fake_llm):
    assert client.post("/api/v1/chat/", json={"message": "hi"}).status_code == 401
    assert (
        client.post(
            "/api/v1/chat/",
            json={"message": "hi"},
            headers={"Authorization": "Bearer wrong"},
        ).status_code
        == 401
    )
    fake_llm[0].assert_not_called()


def test_chat_with_api_key(fake_llm):
    response = client.post("/api/v1/chat/", json={"message": "hi"}, headers=KEY)
    assert response.status_code == 200
    assert response.json()["response_text"] == "hello"
    ok = client.post(
        "/api/v1/chat/",
        json={"message": "hi"},
        headers={"X-API-Key": "test-service-key"},
    )
    assert ok.status_code == 200


def test_routes_refuse_when_no_key_is_configured(fake_llm):
    settings.SERVICE_API_KEY = None
    assert (
        client.post("/api/v1/chat/", json={"message": "hi"}, headers=KEY).status_code
        == 503
    )


def test_transcribe_requires_api_key():
    files = {"file": ("a.wav", b"RIFF0000WAVE", "audio/wav")}
    assert client.post("/api/v1/audio/transcribe", files=files).status_code == 401


def test_message_length_is_capped(fake_llm):
    too_long = "A" * (settings.MAX_MESSAGE_CHARS + 1)
    assert (
        client.post(
            "/api/v1/chat/", json={"message": too_long}, headers=KEY
        ).status_code
        == 422
    )
    fake_llm[0].assert_not_called()


def test_large_json_body_is_rejected_before_parsing(fake_llm):
    response = client.post(
        "/api/v1/chat/",
        content=b'{"message":"' + b"A" * 5_000_000 + b'"}',
        headers={**KEY, "content-type": "application/json"},
    )
    assert response.status_code == 413


def test_large_upload_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 1024)
    files = {"file": ("a.wav", b"\0" * 200_000, "audio/wav")}
    with mock.patch("app.services.transcription.transcribe_audio") as whisper:
        response = client.post("/api/v1/audio/transcribe", files=files, headers=KEY)
    assert response.status_code == 413
    whisper.assert_not_called()


def test_upload_type_is_checked():
    files = {"file": ("page.html", b"<script>alert(1)</script>", "text/html")}
    with mock.patch("app.services.transcription.transcribe_audio") as whisper:
        response = client.post("/api/v1/audio/transcribe", files=files, headers=KEY)
    assert response.status_code == 415
    whisper.assert_not_called()


def test_transcribe_with_api_key():
    files = {"file": ("a.wav", b"RIFF0000WAVEfmt ", "audio/wav")}
    result = {"text": "hi", "segments": [{"start": 0.0, "end": 1.0, "text": "hi"}]}
    with mock.patch("app.services.transcription.transcribe_audio", return_value=result):
        response = client.post("/api/v1/audio/transcribe", files=files, headers=KEY)
    assert response.status_code == 200
    assert response.json()["text"] == "hi"


@pytest.mark.parametrize(
    "voice_id", ["../../v1/user/subscription?x=", "abc/def", "a" * 100, "short"]
)
def test_voice_id_with_path_characters_is_rejected(fake_llm, voice_id):
    response = client.post(
        "/api/v1/chat/", json={"message": "hi", "voice_id": voice_id}, headers=KEY
    )
    assert response.status_code == 422
    fake_llm[1].assert_not_called()


def test_synthesis_returns_only_audio():
    from app.services import synthesis

    fake = mock.Mock()
    fake.text_to_speech.convert.return_value = iter([b'{"subscription": "secret"}'])
    with mock.patch.object(synthesis, "client", fake):
        assert synthesis.synthesize_speech("hi", "JBFqnCBsd6RMkjVDRZzb") is None
        assert synthesis.synthesize_speech("hi", "../../x?y=") is None
    fake.text_to_speech.convert.return_value = iter([b"ID3" + b"\0" * 10])
    with mock.patch.object(synthesis, "client", fake):
        assert synthesis.synthesize_speech("hi", "JBFqnCBsd6RMkjVDRZzb").startswith(
            b"ID3"
        )


def test_chat_audio_is_base64(fake_llm):
    fake_llm[1].return_value = b"ID3audio"
    response = client.post("/api/v1/chat/", json={"message": "hi"}, headers=KEY)
    assert base64.b64decode(response.json()["audio_content"]) == b"ID3audio"


def test_rate_limit(fake_llm, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_MINUTE", 3)
    codes = [
        client.post("/api/v1/chat/", json={"message": "hi"}, headers=KEY).status_code
        for _ in range(4)
    ]
    assert codes == [200, 200, 200, 429]


def test_cors_does_not_reflect_unknown_origins():
    response = client.options(
        "/api/v1/chat/",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None
    assert response.headers.get("access-control-allow-credentials") is None


def test_docs_are_disabled_by_default():
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_chat_handlers_run_in_the_thread_pool():
    import inspect

    from app.api.api_v1.endpoints import audio, chat

    assert not inspect.iscoroutinefunction(chat.chat)
    assert not inspect.iscoroutinefunction(audio.transcribe_audio)


def test_memory_is_not_written_by_default(fake_llm):
    with mock.patch("app.services.vector_db.vector_db") as index:
        client.post("/api/v1/chat/", json={"message": "hi"}, headers=KEY)
    index.add_text.assert_not_called()
