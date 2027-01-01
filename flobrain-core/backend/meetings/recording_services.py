"""Services for saving meeting recordings."""

from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone

from calendar_app.models import CalendarEvent
from .models import MeetingRecording
from .views import _match_occurrence


def save_recording(
    *,
    event,
    occurrence_start,
    storage_key,
    recorded_at=None,
    duration_seconds=0,
    participant_count=0,
    host=None,
    transcript_key="",
):
    """
    Save a recording that has already been uploaded to configured storage.

    The storage keys are private keys, not public URLs.
    """

    if not isinstance(event, CalendarEvent):
        raise ValueError("A valid calendar event is required.")

    if event.event_type != CalendarEvent.TYPE_MEETING:
        raise ValueError("Recordings can only belong to meetings.")

    if not timezone.is_aware(occurrence_start):
        raise ValueError("Occurrence start must include a timezone.")

    if not _match_occurrence(event, occurrence_start):
        raise ValueError("The supplied time is not a valid meeting occurrence.")

    if not storage_key or not default_storage.exists(storage_key):
        raise ValueError("The uploaded recording was not found in storage.")

    if transcript_key and not default_storage.exists(transcript_key):
        raise ValueError("The transcript was not found in storage.")

    if (
        not isinstance(duration_seconds, int)
        or isinstance(duration_seconds, bool)
        or duration_seconds < 0
    ):
        raise ValueError("Duration must be a non-negative integer.")

    if (
        not isinstance(participant_count, int)
        or isinstance(participant_count, bool)
        or participant_count < 0
    ):
        raise ValueError("Participant count must be a non-negative integer.")

    if recorded_at is None:
        recorded_at = timezone.now()

    if not timezone.is_aware(recorded_at):
        raise ValueError("Recorded time must include a timezone.")

    host = host or event.owner

    with transaction.atomic():
        recording, _created = MeetingRecording.objects.update_or_create(
            event=event,
            occurrence_start=occurrence_start,
            defaults={
                "host": host,
                "team": event.team,
                "recorded_at": recorded_at,
                "duration_seconds": duration_seconds,
                "participant_count": participant_count,
                "storage_key": storage_key,
                "transcript_key": transcript_key or "",
                "summary": "",
                "summary_status": MeetingRecording.SUMMARY_PENDING,
            },
        )

        if transcript_key:
            from .tasks import generate_meeting_recording_summary

            transaction.on_commit(
                lambda: generate_meeting_recording_summary.delay(
                    recording.pk
                )
            )

    return recording