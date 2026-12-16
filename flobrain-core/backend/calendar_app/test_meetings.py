from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from . import conferencing
from .ics import build_calendar, escape_text, fold
from .meetings import meetings_attended
from .models import CalendarEvent, MeetingAttendee
from .recurrence import RecurrenceError, occurrence_dates, parse_rule

EVENTS = "/api/calendar/events/"
ZOOM = dict(ZOOM_ACCOUNT_ID="acct", ZOOM_CLIENT_ID="cid", ZOOM_CLIENT_SECRET="secret")


def make_user(name):
    return User.objects.create(email=f"{name}@example.com", username=name, password_hash="x")


def fake_response(status_code=200, payload=None):
    response = mock.Mock()
    response.status_code = status_code
    response.json.return_value = payload or {}
    response.content = b"{}" if payload is not None else b""
    return response


class MeetingTestBase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.lead = make_user("lead")
        self.ana = make_user("ana")
        self.ben = make_user("ben")
        self.outsider = make_user("outsider")
        self.team = Team.objects.create(name="Dev", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.ana, role="member")
        TeamMember.objects.create(team=self.team, user=self.ben, role="member")
        other = Team.objects.create(name="Other", created_by=self.outsider)
        TeamMember.objects.create(team=other, user=self.outsider, role="member")

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def meeting_payload(self, **extra):
        payload = {
            "title": "Sprint planning",
            "event_type": "meeting",
            "date": "2026-12-14",
            "start_time": "10:00:00",
            "end_time": "11:00:00",
            "timezone": "Africa/Lagos",
            "attendee_ids": [str(self.ben.id)],
            "join_url": "https://flolabs.zoom.us/j/123456789",
        }
        payload.update(extra)
        return payload

    def create_meeting(self, user=None, **extra):
        self.auth(user or self.ana)
        response = self.client.post(EVENTS, self.meeting_payload(**extra), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()


class MeetingCrudTests(MeetingTestBase):
    def test_create_meeting_with_attendees(self):
        data = self.create_meeting(
            description="<script>alert(1)</script>Agenda: <b>scope</b>",
            reminders=[10, 30, 10],
            team_id=self.team.id,
        )
        self.assertEqual(data["event_type"], "meeting")
        self.assertEqual(data["description"], "Agenda: scope")
        self.assertEqual(data["reminders"], [10, 30])
        self.assertEqual(data["conferencing"]["provider"], "zoom")
        self.assertEqual(data["conferencing"]["join_url"], "https://flolabs.zoom.us/j/123456789")
        self.assertFalse(data["conferencing"]["managed"])
        self.assertIsNone(data["conferencing_error"])
        self.assertTrue(data["is_organizer"])
        statuses = {a["name"]: (a["response_status"], a["is_organizer"]) for a in data["attendees"]}
        self.assertEqual(statuses, {"ana": ("accepted", True), "ben": ("needs_action", False)})
        # V1 keys are still there.
        for key in ("id", "title", "event_type", "date", "start_time", "end_time", "created_at", "updated_at"):
            self.assertIn(key, data)

    def test_invitee_sees_event_but_cannot_edit_or_delete(self):
        event = self.create_meeting()
        self.auth(self.ben)
        listed = self.client.get(EVENTS, {"month": "2026-12"}).json()
        self.assertEqual([row["id"] for row in listed], [event["id"]])
        self.assertEqual(listed[0]["my_response"], "needs_action")
        url = f"{EVENTS}{event['id']}/"
        self.assertEqual(self.client.patch(url, {"title": "Mine"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)

    def test_outsider_gets_404(self):
        event = self.create_meeting()
        self.auth(self.outsider)
        url = f"{EVENTS}{event['id']}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"title": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.post(f"{url}rsvp/", {"response": "accepted"}, format="json").status_code, 404)
        self.assertEqual(self.client.get(f"{url}ics/").status_code, 404)
        self.assertEqual(self.client.get(EVENTS, {"month": "2026-12"}).json(), [])

    def test_attendees_outside_directory_are_rejected(self):
        self.auth(self.ana)
        response = self.client.post(
            EVENTS, self.meeting_payload(attendee_ids=[str(self.outsider.id)]), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("attendee_ids", response.json())

    def test_validation(self):
        self.auth(self.ana)
        cases = [
            {"surprise": 1},
            {"timezone": "Mars/Base"},
            {"reminders": [1, 2, 3, 4, 5, 6]},
            {"title": "<script></script>"},
            {"description": "x" * 5001},
            {"start_time": "10:00:00", "end_time": "10:00:00"},
            {"team_id": 999999},
        ]
        for extra in cases:
            with self.subTest(extra=extra):
                response = self.client.post(EVENTS, self.meeting_payload(**extra), format="json")
                self.assertEqual(response.status_code, 400, response.content)

    def test_join_url_allowlist(self):
        self.auth(self.ana)
        bad = [
            "https://evil.com/j/1",
            "javascript:alert(1)",
            "http://zoom.us/j/1",
            "https://zoom.us.evil.com/j/1",
            "https://user:pw@zoom.us/j/1",
            "https://zoom.us:8443/j/1",
        ]
        for url in bad:
            with self.subTest(url=url):
                response = self.client.post(EVENTS, self.meeting_payload(join_url=url), format="json")
                self.assertEqual(response.status_code, 400, response.content)
        # Provider/domain mismatch.
        response = self.client.post(
            EVENTS,
            self.meeting_payload(conference_provider="teams", join_url="https://meet.google.com/abc"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        # Detected from the host.
        ok = self.client.post(
            EVENTS, self.meeting_payload(join_url="https://meet.google.com/abc-defg-hij"), format="json"
        )
        self.assertEqual(ok.json()["conferencing"]["provider"], "google_meet")

    def test_zoom_without_config_needs_link(self):
        self.auth(self.ana)
        response = self.client.post(
            EVENTS, self.meeting_payload(join_url="", conference_provider="zoom"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        # A meeting with no link and no provider is fine (in person).
        plain = self.client.post(
            EVENTS, self.meeting_payload(join_url="", location="Room 2"), format="json"
        )
        self.assertEqual(plain.status_code, 201)
        self.assertEqual(plain.json()["conferencing"]["provider"], "none")

    def test_time_change_resets_rsvps_and_bumps_sequence(self):
        event = self.create_meeting()
        self.auth(self.ben)
        self.client.post(f"{EVENTS}{event['id']}/rsvp/", {"response": "accepted"}, format="json")
        self.auth(self.ana)
        response = self.client.patch(f"{EVENTS}{event['id']}/", {"start_time": "09:00:00"}, format="json")
        self.assertEqual(response.status_code, 200)
        ben = next(a for a in response.json()["attendees"] if a["name"] == "ben")
        self.assertEqual(ben["response_status"], "needs_action")
        self.assertEqual(CalendarEvent.objects.get(id=event["id"]).sequence, 1)
        # Title-only edits keep the answer.
        self.auth(self.ben)
        self.client.post(f"{EVENTS}{event['id']}/rsvp/", {"response": "tentative"}, format="json")
        self.auth(self.ana)
        response = self.client.patch(f"{EVENTS}{event['id']}/", {"title": "Planning"}, format="json")
        ben = next(a for a in response.json()["attendees"] if a["name"] == "ben")
        self.assertEqual(ben["response_status"], "tentative")

    def test_update_attendee_list(self):
        event = self.create_meeting()
        self.auth(self.ana)
        response = self.client.patch(
            f"{EVENTS}{event['id']}/", {"attendee_ids": [str(self.lead.id)]}, format="json"
        )
        names = sorted(a["name"] for a in response.json()["attendees"])
        self.assertEqual(names, ["ana", "lead"])

    def test_filter_by_type(self):
        self.create_meeting()
        self.client.post(
            EVENTS,
            {"title": "Gym", "event_type": "life", "date": "2026-12-14", "start_time": "07:00", "end_time": "08:00"},
            format="json",
        )
        rows = self.client.get(EVENTS, {"type": "meeting"}).json()
        self.assertEqual([r["title"] for r in rows], ["Sprint planning"])
        self.assertEqual(self.client.get(EVENTS, {"type": "party"}).status_code, 400)


class RsvpAndAttendanceTests(MeetingTestBase):
    def test_rsvp(self):
        event = self.create_meeting()
        url = f"{EVENTS}{event['id']}/rsvp/"
        self.auth(self.ben)
        self.assertEqual(self.client.post(url, {"response": "maybe"}, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(url, {"response": "accepted", "x": 1}, format="json").status_code, 400
        )
        response = self.client.post(url, {"response": "declined"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["my_response"], "declined")
        self.assertIsNotNone(MeetingAttendee.objects.get(event_id=event["id"], user=self.ben).responded_at)
        self.auth(self.ana)
        self.assertEqual(self.client.post(url, {"response": "accepted"}, format="json").status_code, 400)

    def test_attendance(self):
        past = (timezone.now() - timedelta(days=2)).date().isoformat()
        event = self.create_meeting(date=past, timezone="UTC")
        url = f"{EVENTS}{event['id']}/attendance/"
        payload = {"attendees": [{"user_id": str(self.ben.id), "attended": False}]}
        self.auth(self.ben)
        self.assertEqual(self.client.post(url, payload, format="json").status_code, 403)
        self.auth(self.ana)
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        ben = next(a for a in response.json()["attendees"] if a["name"] == "ben")
        self.assertIs(ben["attended"], False)
        bad = {"attendees": [{"user_id": str(self.outsider.id), "attended": True}]}
        self.assertEqual(self.client.post(url, bad, format="json").status_code, 400)
        self.assertEqual(
            self.client.post(url, {"attendees": [{"user_id": str(self.ben.id), "attended": "yes"}]}, format="json").status_code,
            400,
        )

    def test_attendance_before_start_rejected(self):
        future = (timezone.now() + timedelta(days=3)).date().isoformat()
        event = self.create_meeting(date=future)
        self.auth(self.ana)
        response = self.client.post(
            f"{EVENTS}{event['id']}/attendance/",
            {"attendees": [{"user_id": str(self.ben.id), "attended": True}]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class RecurrenceTests(MeetingTestBase):
    def test_weekly_expansion_in_month_view(self):
        event = self.create_meeting(date="2026-12-01", recurrence="RRULE:FREQ=WEEKLY;BYDAY=TU,TH;COUNT=5")
        self.assertEqual(event["recurrence"], "FREQ=WEEKLY;BYDAY=TU,TH;COUNT=5")
        rows = self.client.get(EVENTS, {"month": "2026-12"}).json()
        self.assertEqual([r["date"] for r in rows], ["2026-12-01", "2026-12-03", "2026-12-08", "2026-12-10", "2026-12-15"])
        self.assertEqual(len({r["occurrence_key"] for r in rows}), 5)
        self.assertTrue(rows[0]["occurrence_start"].startswith("2026-12-01T10:00:00+01:00"))
        later = self.client.get(EVENTS, {"from": "2026-12-09", "to": "2026-12-31"}).json()
        self.assertEqual([r["date"] for r in later], ["2026-12-10", "2026-12-15"])

    def test_rule_parsing(self):
        rule = parse_rule("FREQ=DAILY;INTERVAL=2;UNTIL=20261231", tz_name="Africa/Lagos")
        self.assertEqual(rule.to_string(), "FREQ=DAILY;INTERVAL=2;UNTIL=20261231T225959Z")
        for bad in [
            "FREQ=YEARLY",
            "FREQ=WEEKLY;BYHOUR=9",
            "FREQ=WEEKLY;COUNT=2;UNTIL=20261231",
            "FREQ=WEEKLY;INTERVAL=0",
            "FREQ=WEEKLY;BYDAY=1MO",
            "FREQ=MONTHLY;BYDAY=MO",
            "FREQ=DAILY;COUNT=99999",
            "FREQ=DAILY;FREQ=WEEKLY",
            "nonsense",
        ]:
            with self.subTest(rule=bad):
                with self.assertRaises(RecurrenceError):
                    parse_rule(bad)

    def test_bad_rule_rejected_by_api(self):
        self.auth(self.ana)
        response = self.client.post(EVENTS, self.meeting_payload(recurrence="FREQ=HOURLY"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("recurrence", response.json())

    def test_monthly_last_friday_and_missing_days(self):
        event = CalendarEvent(
            title="x", date=date(2026, 1, 30), start_time=time(9), end_time=time(10),
            recurrence="FREQ=MONTHLY;BYDAY=-1FR;COUNT=3",
        )
        self.assertEqual(list(occurrence_dates(event)), [date(2026, 1, 30), date(2026, 2, 27), date(2026, 3, 27)])
        event.recurrence = "FREQ=MONTHLY;COUNT=3"
        event.date = date(2026, 1, 31)
        self.assertEqual(list(occurrence_dates(event)), [date(2026, 1, 31), date(2026, 3, 31), date(2026, 5, 31)])

    def test_old_open_series_reaches_today(self):
        event = CalendarEvent(
            title="Standup", date=date(2020, 1, 6), start_time=time(9), end_time=time(10),
            recurrence="FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE",
        )
        got = list(occurrence_dates(event, date(2026, 12, 1), date(2026, 12, 31)))
        # Every other week from Mon 2020-01-06.
        for day in got:
            self.assertIn(day.weekday(), (0, 2))
            self.assertEqual(((day - timedelta(days=day.weekday())) - date(2020, 1, 6)).days // 7 % 2, 0)
        self.assertEqual(got, [date(2026, 12, d) for d in (2, 14, 16, 28, 30)])
        daily = CalendarEvent(title="d", date=date(2019, 3, 1), start_time=time(9), end_time=time(10), recurrence="FREQ=DAILY;INTERVAL=3")
        days = list(occurrence_dates(daily, date(2026, 12, 1), date(2026, 12, 10)))
        self.assertTrue(days and all((d - date(2019, 3, 1)).days % 3 == 0 for d in days))
        monthly = CalendarEvent(title="m", date=date(2018, 5, 31), start_time=time(9), end_time=time(10), recurrence="FREQ=MONTHLY")
        self.assertEqual(list(occurrence_dates(monthly, date(2026, 12, 1), date(2027, 1, 31))), [date(2026, 12, 31), date(2027, 1, 31)])

    def test_open_ended_rule_is_capped(self):
        event = CalendarEvent(title="x", date=date(2020, 1, 1), start_time=time(9), end_time=time(10), recurrence="FREQ=DAILY")
        self.assertLessEqual(len(list(occurrence_dates(event))), 1000)


class IcsTests(MeetingTestBase):
    def test_escaping_and_folding(self):
        self.assertEqual(escape_text("a,b;c\\d\ne"), "a\\,b\\;c\\\\d\\ne")
        line = "DESCRIPTION:" + "é" * 80
        folded = fold(line)
        for physical in folded.split("\r\n"):
            self.assertLessEqual(len(physical.encode("utf-8")), 75)
        self.assertEqual(folded.replace("\r\n ", ""), line)

    def test_event_ics(self):
        event = self.create_meeting(
            title="Review, Q4; final", description="Line one\nLine two", reminders=[15],
            recurrence="FREQ=WEEKLY;COUNT=3",
        )
        self.auth(self.ben)
        response = self.client.get(f"{EVENTS}{event['id']}/ics/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/calendar; charset=utf-8")
        self.assertIn("attachment;", response["Content-Disposition"])
        body = response.content.decode()
        unfolded = body.replace("\r\n ", "")
        self.assertTrue(body.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"))
        self.assertIn("SUMMARY:Review\\, Q4\\; final", unfolded)
        self.assertIn("DTSTART;TZID=Africa/Lagos:20261214T100000", unfolded)
        self.assertIn("RRULE:FREQ=WEEKLY;COUNT=3", unfolded)
        self.assertIn("ATTENDEE;CN=\"ben\";ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION:mailto:ben@example.com", unfolded)
        self.assertIn("ORGANIZER;CN=\"ana\":mailto:ana@example.com", unfolded)
        self.assertIn("TRIGGER:-PT15M", unfolded)
        self.assertIn("URL:https://flolabs.zoom.us/j/123456789", unfolded)
        self.assertIn("Line one\\nLine two", unfolded)
        for physical in body.split("\r\n"):
            self.assertLessEqual(len(physical.encode("utf-8")), 75)

    def test_single_event_uses_utc_and_feed(self):
        self.create_meeting()
        response = self.client.get(f"{EVENTS}feed.ics", {"from": "2026-12-01", "to": "2026-12-31"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("DTSTART:20261214T090000Z", response.content.decode())
        empty = self.client.get(f"{EVENTS}feed.ics", {"from": "2027-01-01", "to": "2027-01-31"}).content.decode()
        self.assertNotIn("BEGIN:VEVENT", empty)

    def test_all_day(self):
        event = CalendarEvent.objects.create(
            owner=self.ana, title="Holiday", date=date(2026, 12, 25), start_time=time(0), end_time=time(23, 59, 59), all_day=True,
        )
        body = build_calendar([event])
        self.assertIn("DTSTART;VALUE=DATE:20261225", body)
        self.assertIn("DTEND;VALUE=DATE:20261226", body)


@override_settings(**ZOOM)
class ZoomTests(MeetingTestBase):
    def zoom_calls(self, meeting_status=201):
        token = fake_response(200, {"access_token": "tok", "expires_in": 3600})
        meeting = fake_response(
            meeting_status,
            {"id": 987654321, "join_url": "https://us02web.zoom.us/j/987654321?pwd=abc", "password": "abc123"},
        )
        return token, meeting

    def test_auto_creates_zoom_meeting(self):
        token, meeting = self.zoom_calls()
        with mock.patch.object(conferencing.requests, "post", return_value=token) as post, mock.patch.object(
            conferencing.requests, "request", return_value=meeting
        ) as call:
            data = self.create_meeting(join_url="")
        self.assertEqual(data["conferencing"]["provider"], "zoom")
        self.assertEqual(data["conferencing"]["meeting_id"], "987654321")
        self.assertEqual(data["conferencing"]["passcode"], "abc123")
        self.assertTrue(data["conferencing"]["managed"])
        self.assertEqual(post.call_args.kwargs["params"]["grant_type"], "account_credentials")
        self.assertEqual(post.call_args.kwargs["timeout"], 10)
        method, url = call.call_args.args
        self.assertEqual((method, url), ("POST", "https://api.zoom.us/v2/users/me/meetings"))
        body = call.call_args.kwargs["json"]
        self.assertEqual((body["type"], body["duration"], body["timezone"]), (2, 60, "Africa/Lagos"))
        self.assertEqual(body["start_time"], "2026-12-14T10:00:00")

        # Token is cached; an edit PATCHes the same meeting; delete removes it.
        with mock.patch.object(conferencing.requests, "post") as post, mock.patch.object(
            conferencing.requests, "request", return_value=fake_response(204)
        ) as call:
            self.client.patch(f"{EVENTS}{data['id']}/", {"start_time": "11:00", "end_time": "12:00"}, format="json")
            self.assertEqual(call.call_args.args, ("PATCH", "https://api.zoom.us/v2/meetings/987654321"))
            self.client.delete(f"{EVENTS}{data['id']}/")
            self.assertEqual(call.call_args.args, ("DELETE", "https://api.zoom.us/v2/meetings/987654321"))
            post.assert_not_called()

    def test_zoom_failure_keeps_event(self):
        with mock.patch.object(
            conferencing.requests, "post", side_effect=requests.ConnectionError("down")
        ):
            data = self.create_meeting(join_url="")
        self.assertTrue(CalendarEvent.objects.filter(id=data["id"]).exists())
        self.assertEqual(data["conferencing"]["provider"], "none")
        self.assertIn("Zoom", data["conferencing_error"])

    def test_pasted_link_skips_api(self):
        with mock.patch.object(conferencing.requests, "post") as post:
            data = self.create_meeting()
        post.assert_not_called()
        self.assertFalse(data["conferencing"]["managed"])


class UpcomingAndHelperTests(MeetingTestBase):
    def test_upcoming_meetings(self):
        today = timezone.now().date()
        self.create_meeting(title="Soon", date=(today + timedelta(days=1)).isoformat(), timezone="UTC")
        declined = self.create_meeting(title="Nope", date=(today + timedelta(days=2)).isoformat(), timezone="UTC")
        self.create_meeting(title="Far", date=(today + timedelta(days=60)).isoformat(), timezone="UTC")
        self.auth(self.ben)
        self.client.post(f"{EVENTS}{declined['id']}/rsvp/", {"response": "declined"}, format="json")
        rows = self.client.get("/api/calendar/meetings/upcoming/").json()
        self.assertEqual([r["title"] for r in rows], ["Soon"])
        self.assertFalse(rows[0]["is_live"])
        self.assertEqual(self.client.get("/api/calendar/meetings/upcoming/", {"limit": "x"}).status_code, 400)

    def test_meetings_attended(self):
        self.create_meeting(date="2026-12-01", timezone="UTC", recurrence="FREQ=DAILY;COUNT=5")
        absent = self.create_meeting(title="Retro", date="2026-12-02", timezone="UTC")
        start = datetime(2026, 12, 1, tzinfo=dt_timezone.utc)
        end = datetime(2026, 12, 8, tzinfo=dt_timezone.utc)
        self.assertEqual(meetings_attended(self.ana, start, end), 6)
        self.assertEqual(meetings_attended(self.ben, start, end), 0)  # never accepted
        MeetingAttendee.objects.filter(user=self.ben).update(response_status="accepted")
        MeetingAttendee.objects.filter(user=self.ben, event_id=absent["id"]).update(attended=False)
        self.assertEqual(meetings_attended(self.ben, start, end), 5)
        self.assertEqual(
            meetings_attended(self.ana, start, datetime(2026, 12, 3, tzinfo=dt_timezone.utc)), 3
        )

    def test_requires_auth(self):
        self.client.credentials()
        for url in (EVENTS, f"{EVENTS}feed.ics", "/api/calendar/meetings/upcoming/"):
            self.assertEqual(self.client.get(url).status_code, 401)
