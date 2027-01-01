import io
import uuid
import wave

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from calendar_app.models import CalendarEvent
from calendar_app.recurrence import occurrences
from meetings.models import MeetingRecording
from meetings.recording_services import save_recording


class Command(BaseCommand):
    help = "Create sample private recordings for existing meetings."

    def add_arguments(self, parser):
        parser.add_argument("--event-id", type=int)
        parser.add_argument("--count", type=int, default=3)

    def handle(self, *args, **options):
        count = options["count"]
        event_id = options.get("event_id")

        if count < 1:
            raise CommandError("--count must be at least 1.")

        events = CalendarEvent.objects.filter(
            event_type=CalendarEvent.TYPE_MEETING,
        ).select_related("owner", "team").order_by("-date")

        if event_id:
            events = events.filter(pk=event_id)

        created = 0

        for event in events:
            if not event.owner_id:
                continue

            matching = list(
                occurrences(event, event.date, event.date)
            )
            if not matching:
                continue

            occurrence_start = matching[0][1]

            if MeetingRecording.objects.filter(
                event=event,
                occurrence_start=occurrence_start,
            ).exists():
                continue

            duration = 3
            audio_buffer = io.BytesIO()

            with wave.open(audio_buffer, "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x00\x00" * 8000 * duration)

            unique = uuid.uuid4().hex
            recording_key = default_storage.save(
                f"meeting-recordings/samples/{unique}.wav",
                ContentFile(audio_buffer.getvalue()),
            )

            transcript_key = default_storage.save(
                f"meeting-recordings/samples/{unique}.txt",
                ContentFile(
                    (
                        f"Meeting: {event.title}\n"
                        "Discussion: Project progress and current priorities.\n"
                        "Decision: Continue with the agreed milestones.\n"
                        "Action item: Review progress at the next meeting.\n"
                    ).encode("utf-8")
                ),
            )

            try:
                recording = save_recording(
                    event=event,
                    occurrence_start=occurrence_start,
                    storage_key=recording_key,
                    recorded_at=timezone.now(),
                    duration_seconds=duration,
                    participant_count=2,
                    host=event.owner,
                )

                recording.transcript_key = transcript_key
                recording.summary = (
                    "The team discussed project progress and priorities, "
                    "confirmed the milestones, and agreed to review "
                    "progress at the next meeting."
                )
                recording.summary_status = MeetingRecording.SUMMARY_READY
                recording.save(
                    update_fields=[
                        "transcript_key",
                        "summary",
                        "summary_status",
                        "updated_at",
                    ]
                )

            except Exception:
                default_storage.delete(recording_key)
                default_storage.delete(transcript_key)
                raise

            created += 1
            self.stdout.write(
                f"Created sample recording for: {event.title}"
            )

            if created >= count:
                break

        if created == 0:
            self.stdout.write(
                self.style.WARNING(
                    "No new recordings created. Check that eligible "
                    "meetings exist and do not already have recordings."
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully created {created} sample recording(s)."
            )
        )