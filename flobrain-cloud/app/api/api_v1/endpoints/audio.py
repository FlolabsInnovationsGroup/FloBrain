import os
import tempfile
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.core.config import settings
from app.models.schemas import TranscriptionResponse
from app.services import transcription

router = APIRouter()

# Formats Whisper accepts. The extension decides how the provider reads the file.
ALLOWED_AUDIO = {
    ".wav": {"audio/wav", "audio/x-wav", "audio/wave"},
    ".mp3": {"audio/mpeg", "audio/mp3"},
    ".m4a": {"audio/mp4", "audio/x-m4a", "audio/m4a"},
    ".mp4": {"audio/mp4", "video/mp4"},
    ".webm": {"audio/webm", "video/webm"},
    ".ogg": {"audio/ogg"},
    ".flac": {"audio/flac", "audio/x-flac"},
    ".mpeg": {"audio/mpeg"},
    ".mpga": {"audio/mpeg"},
}
_CHUNK = 1024 * 1024


def _save_limited(upload: UploadFile, suffix: str) -> str:
    """Copy the upload to a temp file, stopping as soon as it passes MAX_UPLOAD_BYTES."""
    limit = settings.MAX_UPLOAD_BYTES
    written = 0
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        path = tmp.name
        try:
            while True:
                chunk = upload.file.read(_CHUNK)
                if not chunk:
                    break
                written += len(chunk)
                if written > limit:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"The file is too large (max {limit // (1024 * 1024)} MB).",
                    )
                tmp.write(chunk)
        except BaseException:
            tmp.close()
            os.remove(path)
            raise
    if written == 0:
        os.remove(path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="The file is empty."
        )
    return path


# Plain `def` so the blocking upload copy and Whisper call run in the thread pool.
@router.post("/transcribe", response_model=TranscriptionResponse)
def transcribe_audio(file: Annotated[UploadFile, File()]):
    suffix = os.path.splitext(file.filename or "")[1].lower()
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if suffix not in ALLOWED_AUDIO or content_type not in ALLOWED_AUDIO[suffix]:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported audio type. Allowed: "
            + ", ".join(sorted(ALLOWED_AUDIO))
            + ".",
        )

    tmp_path = _save_limited(file, suffix)
    try:
        result = transcription.transcribe_audio(tmp_path)
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY, detail="Transcription failed."
            )

        text = result.get("text", "")
        segments = [
            {"start": s["start"], "end": s["end"], "text": s["text"]}
            for s in result.get("segments", [])
        ]
        return {"text": text, "segments": segments}
    finally:
        os.remove(tmp_path)
