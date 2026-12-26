import logging
import re
from typing import Optional

from elevenlabs.client import ElevenLabs

from app.core.config import settings
from app.models.schemas import DEFAULT_VOICE_ID, VOICE_ID_PATTERN

client = (
    ElevenLabs(api_key=settings.ELEVENLABS_API_KEY, timeout=settings.UPSTREAM_TIMEOUT_SECONDS)
    if settings.ELEVENLABS_API_KEY
    else None
)

# MP3 frames start with an ID3 tag or a frame sync.
_MP3_PREFIXES = (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")


def synthesize_speech(text: str, voice_id: str = DEFAULT_VOICE_ID) -> Optional[bytes]:
    """MP3 bytes, or None. Only audio is returned, never another upstream response body."""
    if not client:
        logging.error("ElevenLabs API key not configured.")
        return None
    # Checked here too, so no caller can put path characters into the request URL.
    if not isinstance(voice_id, str) or not re.fullmatch(VOICE_ID_PATTERN, voice_id):
        logging.error("Rejected an invalid ElevenLabs voice id.")
        return None

    try:
        audio = b"".join(
            client.text_to_speech.convert(
                text=text,
                voice_id=voice_id,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128",
            )
        )
    except Exception as e:
        logging.error(f"Speech synthesis failed: {e}")
        return None
    if not audio.startswith(_MP3_PREFIXES):
        logging.error("ElevenLabs returned something that is not MP3 audio; discarded.")
        return None
    return audio
