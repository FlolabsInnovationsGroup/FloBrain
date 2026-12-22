"""
Flo-Timer V2: free-text sessions, rooms, pause/resume, manual entries,
entry editing, goals and the Kimai adapter (Kimai is mocked: no network).
"""

from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from chat.models import ChatRoom, ChatRoomMember
from users.models import Role, UserRole

from .kimai import sync
from .kimai.client import KimaiClient, KimaiConfig, KimaiError, kimai_config
from .models import KimaiLink, KimaiTombstone, TimeEntry, TimeGoal, TimeSegment
from .support import TimeTrackingTestCase, utc

START = "/api/time/start/"
STOP = "/api/time/stop/"
PAUSE = "/api/time/pause/"
RESUME = "/api/time/resume/"
CURRENT = "/api/time/current/"
ENTRIES = "/api/time/entries/"
GOALS = "/api/time/goals/"

KIMAI = {"KIMAI_URL": "https://kimai.example.com", "KIMAI_API_TOKEN": "secret-token"}


def at(moment):
    return mock.patch("django.utils.timezone.now", return_value=moment)


class FloTimerBase(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        self.room = ChatRoom.objects.create(title="Design room", created_by=self.lead)
        ChatRoomMember.objects.create(room=self.room, user=self.ana)
        self.other_room = ChatRoom.objects.create(title="Secret", created_by=self.outsider)
        ChatRoomMember.objects.create(room=self.other_room, user=self.outsider)


class SessionTests(FloTimerBase):
    def test_start_with_typed_task_description_and_room(self):
        self.auth(self.ana)
        response = self.client.post(START, {
            "task_label": "Write release notes",
            "description": "<script>alert(1)</script>Draft v2",
            "room_id": self.room.id,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertIsNone(data["task_id"])
        self.assertEqual(data["title"], "Write release notes")
        self.assertNotIn("<script>", data["description"])
        self.assertEqual((data["room_id"], data["room_name"]), (self.room.id, "Design room"))
        self.assertEqual((data["state"], data["kimai_sync"]), ("running", "disabled"))
        entry = TimeEntry.objects.get()
        self.assertEqual(entry.segments.count(), 1)

    def test_start_needs_a_task_or_text(self):
        self.auth(self.ana)
        response = self.client.post(START, {"room_id": self.room.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("task_id", response.json())

    def test_room_must_be_one_of_mine(self):
        self.auth(self.ana)
        response = self.client.post(START, {"task_label": "x", "room_id": self.other_room.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("room_id", response.json())
        self.assertFalse(TimeEntry.objects.exists())

    def test_pause_resume_stop_excludes_paused_time(self):
        self.auth(self.ana)
        with at(utc(2026, 11, 30, 9)):
            self.client.post(START, {"task_id": self.t1.id}, format="json")
        with at(utc(2026, 11, 30, 9, 30)):
            paused = self.client.post(PAUSE).json()
        self.assertEqual((paused["state"], paused["elapsed_seconds"]), ("paused", 1800))
        with at(utc(2026, 11, 30, 9, 45)):
            resumed = self.client.post(RESUME)
        self.assertEqual(resumed.json()["state"], "running")
        with at(utc(2026, 11, 30, 10)):
            stopped = self.client.post(STOP).json()

        self.assertEqual(stopped["duration_seconds"], 45 * 60)
        self.assertEqual(stopped["paused_seconds"], 15 * 60)
        self.assertEqual(stopped["state"], "stopped")
        segments = list(TimeSegment.objects.values_list("started_at", "ended_at"))
        self.assertEqual(segments, [
            (utc(2026, 11, 30, 9), utc(2026, 11, 30, 9, 30)),
            (utc(2026, 11, 30, 9, 45), utc(2026, 11, 30, 10)),
        ])

    def test_stop_while_paused_does_not_count_the_pause(self):
        self.auth(self.ana)
        with at(utc(2026, 11, 30, 9)):
            self.client.post(START, {"task_label": "Research"}, format="json")
        with at(utc(2026, 11, 30, 9, 20)):
            self.client.post(PAUSE)
        with at(utc(2026, 11, 30, 11)):
            stopped = self.client.post(STOP).json()
        self.assertEqual(stopped["duration_seconds"], 20 * 60)
        self.assertEqual(TimeSegment.objects.get().ended_at, utc(2026, 11, 30, 9, 20))

    def test_pause_and_resume_errors(self):
        self.auth(self.ana)
        self.assertEqual(self.client.post(PAUSE).status_code, 404)
        self.assertEqual(self.client.post(RESUME).status_code, 404)
        self.client.post(START, {"task_label": "x"}, format="json")
        self.assertEqual(self.client.post(RESUME).status_code, 409)
        self.assertEqual(self.client.post(PAUSE).status_code, 200)
        self.assertEqual(self.client.post(PAUSE).status_code, 409)

    def test_a_paused_session_still_blocks_a_new_one(self):
        self.auth(self.ana)
        self.client.post(START, {"task_label": "first"}, format="json")
        self.client.post(PAUSE)
        response = self.client.post(START, {"task_label": "second"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["running_entry"]["state"], "paused")

    def test_current_session_get_and_patch(self):
        self.auth(self.ana)
        self.assertIsNone(self.client.get(CURRENT).json()["entry"])
        self.client.post(START, {"task_label": "x"}, format="json")

        response = self.client.patch(CURRENT, {
            "description": "Now on <b>tests</b>",
            "task_id": self.t1.id,
            "project_id": self.proj_x.id,
            "room_id": self.room.id,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["description"], "Now on tests")
        self.assertEqual((data["task_id"], data["task_label"], data["project_id"]), (self.t1.id, "", self.proj_x.id))
        self.assertEqual(self.client.get(CURRENT).json()["entry"]["id"], data["id"])

        bad = self.client.patch(CURRENT, {"start_time": "2026-11-30T08:00:00Z"}, format="json")
        self.assertEqual(bad.status_code, 400)
        other_team = self.client.patch(CURRENT, {"project_id": self.proj_z.id}, format="json")
        self.assertEqual(other_team.status_code, 400)
        unknown = self.client.patch(CURRENT, {"user": "x"}, format="json")
        self.assertEqual(unknown.status_code, 400)

    def test_patch_current_without_session_is_404(self):
        self.auth(self.ana)
        self.assertEqual(self.client.patch(CURRENT, {"description": "x"}, format="json").status_code, 404)


@override_settings(REPORT_TIMEZONE="UTC")
class ManualEntryTests(FloTimerBase):
    def log(self, **body):
        return self.client.post(ENTRIES, body, format="json")

    def test_log_time_with_date_and_clock_times(self):
        self.auth(self.ana)
        response = self.log(
            project_id=self.proj_x.id, task_label="Wireframes", date="2026-11-02",
            start="09:00", end="10:30", description="Note",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual((data["source"], data["duration_seconds"]), ("manual", 5400))
        self.assertEqual(data["started_at"], "2026-11-02T09:00:00Z")
        self.assertEqual(TimeSegment.objects.count(), 1)

    def test_overlap_future_and_bad_ranges_are_rejected(self):
        self.auth(self.ana)
        self.log(task_label="a", date="2026-11-02", start="09:00", end="10:00")
        overlap = self.log(task_label="b", date="2026-11-02", start="09:30", end="11:00")
        self.assertEqual(overlap.status_code, 409)
        self.assertEqual(overlap.json()["code"], "overlap")
        touching = self.log(task_label="c", date="2026-11-02", start="10:00", end="11:00")
        self.assertEqual(touching.status_code, 201)

        backwards = self.log(task_label="d", date="2026-11-03", start="11:00", end="10:00")
        self.assertEqual(backwards.status_code, 400)
        future_day = (timezone.now() + timedelta(days=2)).date().isoformat()
        future = self.log(task_label="e", date=future_day, start="09:00", end="10:00")
        self.assertEqual(future.status_code, 400)
        too_long = self.log(task_label="f", start_time="2026-10-01T00:00:00Z", end_time="2026-10-02T01:00:00Z")
        self.assertEqual(too_long.status_code, 400)
        nothing = self.log(date="2026-11-04", start="09:00", end="10:00")
        self.assertEqual(nothing.status_code, 400)

    def test_manual_entry_cannot_overlap_the_running_timer(self):
        self.auth(self.ana)
        with at(utc(2026, 11, 30, 9)):
            self.client.post(START, {"task_label": "live"}, format="json")
        response = self.log(task_label="x", start_time="2026-11-30T09:30:00Z", end_time="2026-11-30T09:45:00Z")
        self.assertEqual(response.status_code, 409)

    def test_task_of_another_team_is_403(self):
        self.auth(self.ana)
        response = self.log(task_id=self.beta_task.id, date="2026-11-02", start="09:00", end="10:00")
        self.assertEqual(response.status_code, 403)

    def test_edit_times_collapses_pauses_and_delete(self):
        self.auth(self.ana)
        with at(utc(2026, 11, 30, 9)):
            self.client.post(START, {"task_label": "x"}, format="json")
        with at(utc(2026, 11, 30, 9, 30)):
            self.client.post(PAUSE)
        with at(utc(2026, 11, 30, 10)):
            self.client.post(RESUME)
        with at(utc(2026, 11, 30, 11)):
            entry_id = self.client.post(STOP).json()["id"]
        self.assertEqual(TimeSegment.objects.count(), 2)

        url = f"{ENTRIES}{entry_id}/"
        response = self.client.patch(url, {
            "start_time": "2026-11-30T08:00:00Z", "end_time": "2026-11-30T09:00:00Z", "description": "fixed",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual((response.json()["duration_seconds"], response.json()["paused_seconds"]), (3600, 0))
        self.assertEqual(TimeSegment.objects.count(), 1)

        self.auth(self.ben)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.auth(self.ana)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(TimeEntry.objects.exists())

    def test_running_entry_cannot_be_deleted_or_retimed(self):
        self.auth(self.ana)
        entry_id = self.client.post(START, {"task_label": "x"}, format="json").json()["id"]
        url = f"{ENTRIES}{entry_id}/"
        self.assertEqual(self.client.delete(url).status_code, 409)
        self.assertEqual(self.client.patch(url, {"end_time": "2026-11-30T09:00:00Z"}, format="json").status_code, 400)


@override_settings(REPORT_TIMEZONE="UTC")
class GoalTests(FloTimerBase):
    def test_weekly_goal_counts_this_weeks_project_time(self):
        self.auth(self.ana)
        now = timezone.now()
        self.make_entry(self.ana, self.t1, now - timedelta(minutes=150), seconds=7200, project=self.proj_x)
        self.make_entry(self.ana, self.t1, now - timedelta(days=40), seconds=7200, project=self.proj_x)
        response = self.client.post(GOALS, {
            "title": "Ship designs", "project_id": self.proj_x.id, "target_hours": "2", "period": "weekly",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        goal = response.json()
        self.assertEqual((goal["tracked_hours"], goal["status"], goal["progress"]), (2.0, "completed", 100))
        listing = self.client.get(GOALS).json()
        self.assertEqual([row["id"] for row in listing], [goal["id"]])
        self.assertEqual(sum(row["status"] == "completed" for row in listing), 1)

    def test_goal_validation_and_ownership(self):
        self.auth(self.ana)
        no_deadline = self.client.post(GOALS, {"title": "x", "target_hours": "5"}, format="json")
        self.assertEqual(no_deadline.status_code, 400)
        past = self.client.post(GOALS, {"title": "x", "target_hours": "5", "deadline": "2020-01-01"}, format="json")
        self.assertEqual(past.status_code, 400)
        other_team = self.client.post(GOALS, {
            "title": "x", "target_hours": "5", "period": "monthly", "project_id": self.proj_z.id,
        }, format="json")
        self.assertEqual(other_team.status_code, 404)

        deadline = (timezone.localdate() + timedelta(days=10)).isoformat()
        created = self.client.post(GOALS, {
            "title": "<i>Portfolio</i>", "target_hours": "10", "deadline": deadline,
        }, format="json").json()
        self.assertEqual((created["title"], created["status"]), ("Portfolio", "on_track"))
        url = f"{GOALS}{created['id']}/"
        self.assertEqual(self.client.patch(url, {"target_hours": "12"}, format="json").json()["target_hours"], 12.0)

        self.auth(self.ben)
        self.assertEqual(self.client.patch(url, {"title": "mine"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.auth(self.ana)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(TimeGoal.objects.exists())


class KimaiStatusTests(FloTimerBase):
    def test_only_admins_see_the_sync_status(self):
        self.auth(self.ana)
        self.assertEqual(self.client.get("/api/time/kimai/status/").status_code, 403)
        UserRole.objects.create(user=self.ana, role=Role.objects.get_or_create(name="admin")[0])
        data = self.client.get("/api/time/kimai/status/").json()
        self.assertEqual((data["enabled"], data["reachable"]), (False, None))


class FakeKimai:
    """Stands in for KimaiClient; records what the adapter sends."""

    def __init__(self):
        self.calls = []
        self.next_id = 100
        self.existing = None
        self.fail = None

    def _id(self):
        self.next_id += 1
        return {"id": self.next_id}

    def _record(self, name, *args):
        if self.fail:
            raise self.fail
        self.calls.append((name, *args))

    def find_user(self, term):
        self._record("find_user", term)
        return None

    def create_user(self, **kwargs):
        self._record("create_user", kwargs)
        return self._id()

    def create_customer(self, name):
        self._record("create_customer", name)
        return self._id()

    def create_project(self, name, customer_id):
        self._record("create_project", name, customer_id)
        return self._id()

    def create_activity(self, name):
        self._record("create_activity", name)
        return self._id()

    def find_timesheet_by_marker(self, user_id, marker, since):
        self._record("find", marker)
        if self.existing and marker in self.existing["description"]:
            return self.existing
        return None

    def create_timesheet(self, payload):
        self._record("create_timesheet", payload)
        return self._id()

    def update_timesheet(self, timesheet_id, payload):
        self._record("update_timesheet", timesheet_id, payload)
        return {"id": timesheet_id}

    def delete_timesheet(self, timesheet_id):
        self._record("delete_timesheet", timesheet_id)

    def names(self):
        return [call[0] for call in self.calls]


@override_settings(**KIMAI)
class KimaiSyncTests(FloTimerBase):
    def setUp(self):
        super().setUp()
        self.kimai = FakeKimai()
        self.auth(self.ana)

    def run_session(self):
        with self.captureOnCommitCallbacks(execute=False):
            with at(utc(2026, 11, 30, 9)):
                self.client.post(START, {
                    "task_id": self.t1.id, "project_id": self.proj_x.id, "room_id": self.room.id,
                    "description": "API work",
                }, format="json")
            with at(utc(2026, 11, 30, 9, 30)):
                self.client.post(PAUSE)
            with at(utc(2026, 11, 30, 9, 45)):
                self.client.post(RESUME)
            with at(utc(2026, 11, 30, 10)):
                self.client.post(STOP)
        return TimeEntry.objects.get()

    def test_every_change_flags_the_entry_and_queues_a_sync(self):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            self.client.post(START, {"task_label": "x"}, format="json")
        self.assertTrue(TimeEntry.objects.get().kimai_pending)
        self.assertEqual(len(callbacks), 1)
        self.assertEqual(self.client.get(CURRENT).json()["entry"]["kimai_sync"], "pending")

    def test_paused_session_becomes_two_kimai_timesheets(self):
        entry = self.run_session()
        self.assertEqual(sync.sync_entry(entry.pk, client=self.kimai), "synced")

        created = [call[1] for call in self.kimai.calls if call[0] == "create_timesheet"]
        self.assertEqual(len(created), 2)
        first, second = created
        self.assertEqual((first["begin"], first["end"]), ("2026-11-30T09:00:00", "2026-11-30T09:30:00"))
        self.assertEqual((second["begin"], second["end"]), ("2026-11-30T09:45:00", "2026-11-30T10:00:00"))
        self.assertIn("Build API", first["description"])
        self.assertIn("API work", first["description"])
        self.assertIn("Room: Design room", first["description"])
        self.assertEqual(first["tags"], f"flobrain,task-{self.t1.id},room-{self.room.id}")
        user_call = next(call for call in self.kimai.calls if call[0] == "create_user")
        self.assertEqual(user_call[1]["email"], self.ana.email)
        self.assertNotIn("password", str(KimaiLink.objects.values()))

        entry.refresh_from_db()
        self.assertFalse(entry.kimai_pending)
        self.assertFalse(TimeSegment.objects.filter(kimai_dirty=True).exists())
        self.assertEqual(set(KimaiLink.objects.values_list("kind", flat=True)), {"user", "customer", "project", "activity"})

        # Idempotent: nothing left to send.
        before = len(self.kimai.calls)
        self.assertEqual(sync.sync_entry(entry.pk, client=self.kimai), "synced")
        self.assertEqual(len(self.kimai.calls), before)

    def test_running_session_is_sent_without_end_then_updated_on_stop(self):
        with self.captureOnCommitCallbacks(execute=False):
            with at(utc(2026, 11, 30, 9)):
                self.client.post(START, {"task_label": "Live"}, format="json")
        entry = TimeEntry.objects.get()
        sync.sync_entry(entry.pk, client=self.kimai)
        created = next(call[1] for call in self.kimai.calls if call[0] == "create_timesheet")
        self.assertNotIn("end", created)
        self.assertIn("General", next(call[1] for call in self.kimai.calls if call[0] == "create_project"))

        with self.captureOnCommitCallbacks(execute=False):
            with at(utc(2026, 11, 30, 10)):
                self.client.post(STOP)
        sync.sync_entry(entry.pk, client=self.kimai)
        update = [call for call in self.kimai.calls if call[0] == "update_timesheet"][-1]
        self.assertEqual(update[2]["end"], "2026-11-30T10:00:00")

    def test_interrupted_run_reuses_the_existing_timesheet(self):
        entry = self.run_session()
        first = entry.segments.order_by("started_at").first()
        self.kimai.existing = {"id": 555, "description": f"x {sync.segment_marker(first)}"}
        sync.sync_entry(entry.pk, client=self.kimai)
        # Only the second segment is new in Kimai.
        self.assertEqual(self.kimai.names().count("create_timesheet"), 1)
        self.assertEqual(TimeSegment.objects.get(pk=first.pk).kimai_id, 555)

    def test_failures_are_retried_with_backoff_then_marked_failed(self):
        entry = self.run_session()
        self.kimai.fail = KimaiError("down", status=503, retryable=True)
        self.assertEqual(sync.sync_entry(entry.pk, client=self.kimai), "failed")
        entry.refresh_from_db()
        self.assertEqual(entry.kimai_attempts, 1)
        self.assertIsNotNone(entry.kimai_next_attempt_at)
        self.assertNotIn("secret-token", entry.kimai_error)
        self.assertNotIn(entry.pk, sync.due_entry_ids())

        self.kimai.fail = KimaiError("bad request", status=400, retryable=False)
        TimeEntry.objects.filter(pk=entry.pk).update(kimai_next_attempt_at=timezone.now())
        sync.sync_entry(entry.pk, client=self.kimai)
        entry.refresh_from_db()
        self.assertIsNone(entry.kimai_next_attempt_at)
        self.assertEqual(sync.sync_status()["failed"], 1)
        self.assertEqual(self.client.get(f"{ENTRIES}{entry.pk}/").json()["kimai_sync"], "failed")

        # The timer itself kept working the whole time.
        self.assertEqual(entry.duration, 45 * 60)

    def test_deleted_entry_deletes_its_kimai_timesheets(self):
        entry = self.run_session()
        sync.sync_entry(entry.pk, client=self.kimai)
        with self.captureOnCommitCallbacks(execute=False):
            self.assertEqual(self.client.delete(f"{ENTRIES}{entry.pk}/").status_code, 204)
        self.assertEqual(KimaiTombstone.objects.count(), 2)
        self.assertEqual(sync.process_tombstones(client=self.kimai), 2)
        self.assertEqual(self.kimai.names().count("delete_timesheet"), 2)
        self.assertFalse(KimaiTombstone.objects.exists())

    def test_disabled_without_settings_and_http_needs_opt_in(self):
        with override_settings(KIMAI_URL="", KIMAI_API_TOKEN=""):
            self.assertIsNone(kimai_config())
            self.assertEqual(sync.sync_entry(1), "disabled")
        # Explicit False: docker-compose sets KIMAI_ALLOW_HTTP=true for local dev.
        with override_settings(KIMAI_URL="http://kimai:8001", KIMAI_ALLOW_HTTP=False):
            self.assertIsNone(kimai_config())
        with override_settings(KIMAI_URL="http://kimai:8001", KIMAI_ALLOW_HTTP=True):
            self.assertIsNotNone(kimai_config())


class KimaiClientTests(FloTimerBase):
    def make(self, status_code=200, body=b'{"id": 7}'):
        response = mock.Mock(status_code=status_code, content=body, text=body.decode())
        response.json.side_effect = lambda: __import__("json").loads(body)
        session = mock.Mock(headers={})
        session.request.return_value = response
        client = KimaiClient(
            KimaiConfig(base_url="https://kimai.example.com", token="tok", timeout=5, verify_tls=True),
            session=session,
        )
        return client, session

    def test_sends_bearer_token_json_and_no_redirects(self):
        client, session = self.make()
        self.assertEqual(client.create_timesheet({"begin": "x"}), {"id": 7})
        self.assertEqual(session.headers["Authorization"], "Bearer tok")
        args, kwargs = session.request.call_args
        self.assertEqual(args, ("POST", "https://kimai.example.com/api/timesheets"))
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(kwargs["timeout"], 5)

    def test_error_mapping(self):
        from .kimai.client import KimaiNotFound

        client, _ = self.make(404, b"{}")
        with self.assertRaises(KimaiNotFound):
            client.update_timesheet(1, {})
        client, _ = self.make(400, b'{"message": "Validation Failed"}')
        with self.assertRaises(KimaiError) as ctx:
            client.create_timesheet({})
        self.assertFalse(ctx.exception.retryable)
        client, _ = self.make(502, b"bad gateway")
        with self.assertRaises(KimaiError) as ctx:
            client.create_timesheet({})
        self.assertTrue(ctx.exception.retryable)
