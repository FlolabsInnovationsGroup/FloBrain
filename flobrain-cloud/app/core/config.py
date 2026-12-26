from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Caipo Backend"
    API_V1_STR: str = "/api/v1"

    OPENAI_API_KEY: Optional[str] = None
    ELEVENLABS_API_KEY: Optional[str] = None

    # Every /api/v1 route requires "Authorization: Bearer <SERVICE_API_KEY>"
    # (or "X-API-Key"). Without it set, those routes answer 503: the service
    # never runs open to the internet.
    SERVICE_API_KEY: Optional[str] = None

    # Browser origins allowed to call the service (comma-separated). Empty = none;
    # server-to-server callers don't need CORS.
    CORS_ALLOWED_ORIGINS: List[str] = []

    # Request limits (security report findings 1 and 2).
    MAX_UPLOAD_BYTES: int = 25 * 1024 * 1024
    MAX_MESSAGE_CHARS: int = 4000
    RATE_LIMIT_PER_MINUTE: int = 30
    # Calls to OpenAI / ElevenLabs give up after this many seconds.
    UPSTREAM_TIMEOUT_SECONDS: float = 60.0

    # Keep chat messages in the shared vector index. Off by default: the index is
    # not partitioned per user, so anything written there is visible to every caller.
    STORE_CHAT_MEMORY: bool = False

    # /docs, /redoc and /openapi.json; off unless explicitly enabled.
    ENABLE_DOCS: bool = False

    @field_validator("CORS_ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            return [o.strip() for o in value.split(",") if o.strip()]
        return value

    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )


settings = Settings()
