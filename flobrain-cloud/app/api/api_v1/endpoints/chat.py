import base64
import logging

from fastapi import APIRouter

from app.core.config import settings
from app.models.schemas import ChatRequest, ChatResponse
from app.services import llm, synthesis, vector_db

router = APIRouter()
logger = logging.getLogger(__name__)


# Plain `def`, not `async def`: the OpenAI / ElevenLabs / FAISS calls block, so
# FastAPI must run this in its thread pool instead of on the event loop, where one
# slow call would stall every other request (security report finding 1).
@router.post("/", response_model=ChatResponse)
def chat(request: ChatRequest):
    # 1. Retrieve context (text lookup by id is not implemented yet).
    context = ""

    # 2. Generate Response
    messages = [{"role": "system", "content": "You are a helpful assistant."}]
    if context:
        messages.append({"role": "user", "content": f"Context: {context}"})
    messages.append({"role": "user", "content": request.message})

    response_text = llm.generate_response(messages)

    # 3. Synthesize Speech (Optional)
    audio_content = None
    if request.voice_id:
        audio_bytes = synthesis.synthesize_speech(response_text, request.voice_id)
        if audio_bytes:
            audio_content = base64.b64encode(audio_bytes).decode("utf-8")

    # 4. Save to the shared vector index only when enabled (it is not per user).
    if settings.STORE_CHAT_MEMORY:
        try:
            vector_db.vector_db.add_text(request.message)
            vector_db.vector_db.add_text(response_text)
        except Exception:
            logger.exception("Failed to save to memory")

    return {"response_text": response_text, "audio_content": audio_content}
