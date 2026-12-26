from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.config import settings

DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"
# ElevenLabs voice ids are short alphanumeric strings. The pattern keeps "/", "."
# and "?" out of the request path built from it (security report finding 3).
VOICE_ID_PATTERN = r"^[A-Za-z0-9]{10,40}$"


class TranscriptionSegment(BaseModel):
    start: float
    end: float
    text: str


class TranscriptionResponse(BaseModel):
    text: str
    segments: List[TranscriptionSegment] = []


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=settings.MAX_MESSAGE_CHARS)
    voice_id: Optional[str] = Field(default=DEFAULT_VOICE_ID, pattern=VOICE_ID_PATTERN)


class ChatResponse(BaseModel):
    response_text: str
    audio_content: Optional[str] = None  # Base64 encoded audio
