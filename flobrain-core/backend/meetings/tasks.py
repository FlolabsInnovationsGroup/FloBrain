"""Celery tasks for meeting recordings."""

import logging

from celery import shared_task
from django.core.files.storage import default_storage

from brain.llm.multimodal_adapter import (
    MultimodalLLMAdapter,
    MultimodalServiceError,
)

from .models import MeetingRecording

logger = logging.getLogger(__name__)

MAX_TRANSCRIPT_LENGTH = 200_000


@shared_task(
    bind=True,
    max_retries=2,
    ignore_result=True,
    name="meetings.tasks.generate_meeting_recording_summary",
)
def generate_meeting_recording_summary(self, recording_id):
    """Generate and save an AI summary from a stored transcript."""

    recording = (
        MeetingRecording.objects
        .select_related("host")
        .filter(pk=recording_id)
        .first()
    )

    if recording is None:
        logger.warning("Recording %s no longer exists.", recording_id)
        return

    if not recording.transcript_key:
        logger.warning(
            "Recording %s has no transcript yet.",
            recording_id,
        )
        return

    try:
        with default_storage.open(recording.transcript_key, "rb") as file:
            transcript = file.read(MAX_TRANSCRIPT_LENGTH)

        if isinstance(transcript, bytes):
            transcript = transcript.decode("utf-8", errors="replace")

        transcript = transcript.strip()

        if not transcript:
            raise ValueError("The meeting transcript is empty.")

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a meeting assistant. Create a concise, "
                    "accurate meeting summary. Include key discussion "
                    "points, decisions, and action items when present. "
                    "Do not invent information."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Summarize this meeting transcript:\n\n"
                    + transcript
                ),
            },
        ]

        result = MultimodalLLMAdapter().generate(
            messages,
            user=recording.host,
        )

        summary = result.generated_response.strip()

        if not summary:
            raise ValueError("The AI service returned an empty summary.")

        MeetingRecording.objects.filter(pk=recording.pk).update(
            summary=summary,
            summary_status=MeetingRecording.SUMMARY_READY,
        )

        logger.info(
            "Generated summary for meeting recording %s.",
            recording.pk,
        )

    except MultimodalServiceError as exc:
        logger.exception(
            "AI summary generation failed for recording %s.",
            recording_id,
        )

        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=30)

        MeetingRecording.objects.filter(pk=recording_id).update(
            summary_status=MeetingRecording.SUMMARY_FAILED,
        )

    except Exception:
        logger.exception(
            "Summary generation failed for recording %s.",
            recording_id,
        )

        MeetingRecording.objects.filter(pk=recording_id).update(
            summary_status=MeetingRecording.SUMMARY_FAILED,
        )