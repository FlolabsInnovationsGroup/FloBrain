from datetime import date, time, timedelta
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from calendar_app.models import CalendarEvent, MeetingAttendee
from calendar_app.recurrence import occurrences
from meetings.models import MeetingRecording
from meetings.recording_services import save_recording
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User


BASE = "/api/meetings/recordings/"


class MeetingRecordingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.host = User.objects.create(
            email="recording-host@example.com",
            username="recording_host",
            password_hash="x",
        )
        self.invitee = User.objects.create(
            email="recording-invitee@example.com",
            username="recording_invitee",
            password_hash="x",
        )
        self.outsider = User.objects.create(
            email="recording-outsider@example.com",
            username="recording_outsider",
            password_hash="x",
        )

        today = timezone.localdate()
        self.event = CalendarEvent.objects.create(
            title="Recording test meeting",
            event_type="meeting",
            date=today,
            start_time=time(10, 0),
            end_time=time(11, 0),
            timezone="UTC",
            owner=self.host,
        )
        self.occurrence_start = timezone.make_aware(
            timezone.datetime.combine(today, timezone.datetime.min.time())
            .replace(hour=10),
            timezone=timezone.get_current_timezone(),
        )

        self.recording_key = default_storage.save(
            "meeting-recordings/test-recording.wav",
            ContentFile(b"test recording data"),
        )
        self.transcript_key = default_storage.save(
            "meeting-recordings/test-transcript.txt",
            ContentFile(b"Discussed project milestones and next steps."),
        )

        self.recording = MeetingRecording.objects.create(
            event=self.event,
            occurrence_start=self.occurrence_start,
            host=self.host,
            recorded_at=timezone.now(),
            duration_seconds=125,
            participant_count=2,
            storage_key=self.recording_key,
            transcript_key=self.transcript_key,
            summary="Project milestones were discussed.",
            summary_status=MeetingRecording.SUMMARY_READY,
        )

    def tearDown(self):
        for key in (self.recording_key, self.transcript_key):
            if default_storage.exists(key):
                default_storage.delete(key)

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    def test_host_can_list_recordings(self):
        self.auth(self.host)
        response = self.client.get(BASE, {"range": "month"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["items"]), 1)
        self.assertEqual(
            response.json()["items"][0]["title"],
            self.event.title,
        )

    def test_invitee_can_view_recording(self):
        MeetingAttendee.objects.create(
            event=self.event,
            user=self.invitee,
        )
        self.auth(self.invitee)
        response = self.client.get(f"{BASE}{self.recording.pk}/")
        self.assertEqual(response.status_code, 200)

    def test_outsider_gets_404(self):
        self.auth(self.outsider)
        response = self.client.get(f"{BASE}{self.recording.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_declined_invitee_gets_404(self):
        attendee = MeetingAttendee.objects.create(
            event=self.event,
            user=self.invitee,
        )
        attendee.response_status = MeetingAttendee.DECLINED
        attendee.save(update_fields=["response_status"])
        self.auth(self.invitee)
        response = self.client.get(f"{BASE}{self.recording.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_play_streams_private_recording(self):
        self.auth(self.host)
        response = self.client.get(f"{BASE}{self.recording.pk}/play/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("private", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), b"test recording data")

    def test_invalid_custom_range_is_rejected(self):
        self.auth(self.host)
        response = self.client.get(BASE, {"range": "custom", "from": "bad"})
        self.assertEqual(response.status_code, 400)

    def test_recording_service_accepts_recurring_occurrence(self):
        self.event.recurrence = "FREQ=WEEKLY;COUNT=3"
        self.event.save(update_fields=["recurrence"])

        next_date = self.event.date + timedelta(days=7)
        occurrences_for_date = list(
            occurrences(self.event, next_date, next_date)
        )
        self.assertTrue(occurrences_for_date)
        next_start = occurrences_for_date[0][1]

        key = default_storage.save(
            "meeting-recordings/recurring-test.wav",
            ContentFile(b"recurring recording"),
        )
        try:
            recording = save_recording(
                event=self.event,
                occurrence_start=next_start,
                storage_key=key,
                host=self.host,
            )
            self.assertEqual(recording.occurrence_start, next_start)
        finally:
            if default_storage.exists(key):
                default_storage.delete(key)

    def test_recording_service_rejects_invalid_occurrence(self):
        key = default_storage.save(
            "meeting-recordings/invalid-occurrence.wav",
            ContentFile(b"invalid occurrence"),
        )
        try:
            invalid_start = self.occurrence_start + timedelta(days=2)
            with self.assertRaises(ValueError):
                save_recording(
                    event=self.event,
                    occurrence_start=invalid_start,
                    storage_key=key,
                    host=self.host,
                )
        finally:
            if default_storage.exists(key):
                default_storage.delete(key)
