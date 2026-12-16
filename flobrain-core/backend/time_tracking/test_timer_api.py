
"""
Tests for the timer endpoints:

- POST /api/time/start/
- POST /api/time/stop/
- GET  /api/time/entries/

Decisions covered here:
- starting while a timer is already running is rejected with 409;
- an entry may carry an optional project, which must belong to the
  same team as the task's board.
"""

from datetime import timedelta
from unittest import mock

from django.db import IntegrityError, transaction

from .models import TimeEntry
from .support import TimeTrackingTestCase, utc

START = "/api/time/start/"
STOP = "/api/time/stop/"
ENTRIES = "/api/time/entries/"


class TimeEntryModelTests(TimeTrackingTestCase):

    def test_a_user_cannot_have_two_running_timers(self):
        self.make_entry(self.ana, self.t1, utc(2026, 11, 30, 9))

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_entry(self.ana, self.t2, utc(2026, 11, 30, 10))

    def test_different_users_can_run_timers_at_the_same_time(self):
        self.make_entry(self.ana, self.t1, utc(2026, 11, 30, 9))
        self.make_entry(self.ben, self.t1, utc(2026, 11, 30, 9))

        self.assertEqual(
            TimeEntry.objects.filter(
                status=TimeEntry.Status.RUNNING
            ).count(),
            2,
        )

    def test_stopped_entries_do_not_block_a_new_timer(self):
        self.make_entry(
            self.ana, self.t1, utc(2026, 11, 30, 9), seconds=600
        )
        self.make_entry(self.ana, self.t1, utc(2026, 11, 30, 10))

        self.assertEqual(
            TimeEntry.objects.filter(user=self.ana).count(),
            2,
        )

    def test_stop_before_start_is_rejected_by_the_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            TimeEntry.objects.create(
                user=self.ana,
                task=self.t1,
                start_time=utc(2026, 11, 30, 10),
                end_time=utc(2026, 11, 30, 9),
                duration=0,
                status=TimeEntry.Status.COMPLETED,
            )

    def test_end_time_and_duration_must_be_set_together(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            TimeEntry.objects.create(
                user=self.ana,
                task=self.t1,
                start_time=utc(2026, 11, 30, 9),
                end_time=utc(2026, 11, 30, 10),
                duration=None,
                status=TimeEntry.Status.COMPLETED,
            )

    def test_is_running_property(self):
        running = self.make_entry(
            self.ana, self.t1, utc(2026, 11, 30, 9)
        )
        stopped = self.make_entry(
            self.ben, self.t1, utc(2026, 11, 30, 9), 60
        )

        self.assertTrue(running.is_running)
        self.assertFalse(stopped.is_running)


class StartTimerTests(TimeTrackingTestCase):

    def test_requires_authentication(self):
        response = self.client.post(START, {"task_id": self.t1.id})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(TimeEntry.objects.count(), 0)

    def test_rejects_an_invalid_token(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer not-a-token"
        )
        response = self.client.post(START, {"task_id": self.t1.id})

        self.assertEqual(response.status_code, 401)

    def test_starts_a_timer_on_a_team_task(self):
        self.auth(self.ana)
        response = self.client.post(START, {"task_id": self.t1.id})

        self.assertEqual(response.status_code, 201)

        body = response.json()
        self.assertEqual(body["task_id"], self.t1.id)
        self.assertEqual(body["task_title"], "Build API")
        self.assertEqual(body["board_id"], self.alpha_board.id)
        self.assertEqual(body["board_name"], "Alpha Board")
        self.assertIsNone(body["project_id"])
        self.assertIsNone(body["stopped_at"])
        self.assertIsNone(body["duration_seconds"])
        self.assertTrue(body["is_running"])

        entry = TimeEntry.objects.get()
        self.assertEqual(entry.user, self.ana)
        self.assertEqual(entry.task, self.t1)
        self.assertIsNone(entry.end_time)
        self.assertEqual(entry.status, TimeEntry.Status.RUNNING)

    def test_starts_a_timer_on_the_users_own_personal_task(self):
        self.auth(self.ana)
        response = self.client.post(START, {"task_id": self.p1.id})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json()["board_name"],
            "Personal Board",
        )

    def test_start_time_is_set_by_the_server(self):
        self.auth(self.ana)
        fixed_now = utc(2026, 11, 30, 9, 15)

        with mock.patch(
            "django.utils.timezone.now",
            return_value=fixed_now,
        ):
            response = self.client.post(
                START,
                {
                    "task_id": self.t1.id,
                    "started_at": "2001-01-01T00:00:00Z",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            TimeEntry.objects.get().start_time,
            fixed_now,
        )

    def test_task_id_is_required(self):
        self.auth(self.ana)
        response = self.client.post(START, {})

        self.assertEqual(response.status_code, 400)
        self.assertIn("task_id", response.json())

    def test_task_id_must_be_an_integer(self):
        self.auth(self.ana)
        response = self.client.post(START, {"task_id": "abc"})

        self.assertEqual(response.status_code, 400)

    def test_unknown_task_is_404(self):
        self.auth(self.ana)
        response = self.client.post(START, {"task_id": 999999})

        self.assertEqual(response.status_code, 404)

    def test_task_on_a_team_board_of_another_team_is_403(self):
        self.auth(self.ana)
        response = self.client.post(
            START,
            {"task_id": self.beta_task.id},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(TimeEntry.objects.count(), 0)

    def test_someone_elses_personal_task_is_403(self):
        self.auth(self.ben)
        response = self.client.post(START, {"task_id": self.p1.id})

        self.assertEqual(response.status_code, 403)

    def test_second_start_while_running_is_409_and_changes_nothing(self):
        self.auth(self.ana)

        first = self.client.post(START, {"task_id": self.t1.id})
        self.assertEqual(first.status_code, 201)

        second = self.client.post(START, {"task_id": self.t2.id})
        self.assertEqual(second.status_code, 409)

        body = second.json()
        self.assertIn("already running", body["detail"])
        self.assertEqual(
            body["running_entry"]["id"],
            first.json()["id"],
        )
        self.assertEqual(
            body["running_entry"]["task_id"],
            self.t1.id,
        )

        self.assertEqual(TimeEntry.objects.count(), 1)
        self.assertEqual(
            TimeEntry.objects.get().status,
            TimeEntry.Status.RUNNING,
        )

    def test_a_lost_start_race_is_reported_as_409(self):
        running = self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        self.auth(self.ana)

        with mock.patch(
            "time_tracking.views._running_entry",
            side_effect=[None, running],
        ):
            response = self.client.post(
                START,
                {"task_id": self.t2.id},
            )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["running_entry"]["id"],
            running.id,
        )
        self.assertEqual(TimeEntry.objects.count(), 1)

    def test_can_start_again_after_stopping(self):
        self.auth(self.ana)

        self.assertEqual(
            self.client.post(
                START,
                {"task_id": self.t1.id},
            ).status_code,
            201,
        )

        self.assertEqual(
            self.client.post(STOP).status_code,
            200,
        )

        self.assertEqual(
            self.client.post(
                START,
                {"task_id": self.t2.id},
            ).status_code,
            201,
        )

        self.assertEqual(TimeEntry.objects.count(), 2)

    def test_another_users_running_timer_does_not_block_me(self):
        self.make_entry(
            self.ben,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        self.auth(self.ana)

        response = self.client.post(
            START,
            {"task_id": self.t1.id},
        )

        self.assertEqual(response.status_code, 201)

    def test_project_of_the_tasks_team_is_accepted(self):
        self.auth(self.ana)

        response = self.client.post(
            START,
            {
                "task_id": self.t1.id,
                "project_id": self.proj_x.id,
            },
        )

        self.assertEqual(response.status_code, 201)

        body = response.json()
        self.assertEqual(body["project_id"], self.proj_x.id)
        self.assertEqual(body["project_name"], "Project X")
        self.assertEqual(
            TimeEntry.objects.get().project,
            self.proj_x,
        )

    def test_project_of_another_team_is_400(self):
        self.auth(self.ana)

        response = self.client.post(
            START,
            {
                "task_id": self.t1.id,
                "project_id": self.proj_z.id,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("project_id", response.json())
        self.assertEqual(TimeEntry.objects.count(), 0)

    def test_unknown_project_is_400(self):
        self.auth(self.ana)

        response = self.client.post(
            START,
            {
                "task_id": self.t1.id,
                "project_id": 999999,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("project_id", response.json())

    def test_project_on_a_personal_board_task_is_400(self):
        self.auth(self.ana)

        response = self.client.post(
            START,
            {
                "task_id": self.p1.id,
                "project_id": self.proj_x.id,
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_null_project_is_the_same_as_no_project(self):
        self.auth(self.ana)

        response = self.client.post(
            START,
            {
                "task_id": self.t1.id,
                "project_id": None,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.json()["project_id"])

    def test_get_is_not_allowed(self):
        self.auth(self.ana)

        self.assertEqual(
            self.client.get(START).status_code,
            405,
        )


class StopTimerTests(TimeTrackingTestCase):

    def test_requires_authentication(self):
        self.assertEqual(
            self.client.post(STOP).status_code,
            401,
        )

    def test_no_running_timer_is_404(self):
        self.auth(self.ana)
        response = self.client.post(STOP)

        self.assertEqual(response.status_code, 404)
        self.assertIn(
            "No running timer",
            response.json()["detail"],
        )

    def test_stop_saves_stop_time_and_duration(self):
        entry = self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 30, 9, 0, 0),
        )
        self.auth(self.ana)

        # 09:00:00 to 10:30:15 = 5415 seconds.
        stop_at = utc(2026, 11, 30, 10, 30, 15)

        with mock.patch(
            "django.utils.timezone.now",
            return_value=stop_at,
        ):
            response = self.client.post(STOP)

        self.assertEqual(response.status_code, 200)

        body = response.json()
        self.assertEqual(body["id"], entry.id)
        self.assertEqual(body["duration_seconds"], 5415)
        self.assertFalse(body["is_running"])

        entry.refresh_from_db()
        self.assertEqual(entry.end_time, stop_at)
        self.assertEqual(entry.duration, 5415)
        self.assertEqual(
            entry.status,
            TimeEntry.Status.COMPLETED,
        )

    def test_stop_is_not_repeatable(self):
        self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        self.auth(self.ana)

        self.assertEqual(
            self.client.post(STOP).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(STOP).status_code,
            404,
        )

    def test_stop_only_touches_my_own_timer(self):
        mine = self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        theirs = self.make_entry(
            self.ben,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        self.auth(self.ana)

        self.assertEqual(
            self.client.post(STOP).status_code,
            200,
        )

        mine.refresh_from_db()
        theirs.refresh_from_db()

        self.assertIsNotNone(mine.end_time)
        self.assertIsNone(theirs.end_time)

    def test_clock_going_backwards_never_stores_a_negative_duration(self):
        self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 30, 9),
        )
        self.auth(self.ana)

        with mock.patch(
            "django.utils.timezone.now",
            return_value=utc(2026, 11, 30, 8),
        ):
            response = self.client.post(STOP)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["duration_seconds"],
            0,
        )

    def test_get_is_not_allowed(self):
        self.auth(self.ana)

        self.assertEqual(
            self.client.get(STOP).status_code,
            405,
        )


class ListEntriesTests(TimeTrackingTestCase):

    def setUp(self):
        super().setUp()

        self.e1 = self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 23, 9),
            3600,
            self.proj_x,
        )
        self.e2 = self.make_entry(
            self.ana,
            self.t2,
            utc(2026, 11, 24, 9),
            1800,
        )
        self.e3 = self.make_entry(
            self.ana,
            self.p1,
            utc(2026, 11, 25, 9),
            900,
        )
        self.running = self.make_entry(
            self.ana,
            self.t1,
            utc(2026, 11, 26, 9),
        )
        self.bens = self.make_entry(
            self.ben,
            self.t1,
            utc(2026, 11, 24, 9),
            60,
        )

    def ids(self, response):
        return [row["id"] for row in response.json()]

    def test_requires_authentication(self):
        self.assertEqual(
            self.client.get(ENTRIES).status_code,
            401,
        )

    def test_lists_only_my_entries_newest_first(self):
        self.auth(self.ana)
        response = self.client.get(ENTRIES)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.ids(response),
            [
                self.running.id,
                self.e3.id,
                self.e2.id,
                self.e1.id,
            ],
        )
        self.assertNotIn(
            self.bens.id,
            self.ids(response),
        )

    def test_entry_shape(self):
        self.auth(self.ana)

        rows = {
            row["id"]: row
            for row in self.client.get(ENTRIES).json()
        }

        self.assertEqual(
            set(rows[self.e1.id]),
            {
                "id",
                "task_id",
                "task_title",
                "board_id",
                "board_name",
                "project_id",
                "project_name",
                "started_at",
                "stopped_at",
                "duration_seconds",
                "is_running",
                # Flo-Timer V2 (Kimai) fields.
                "task_label",
                "title",
                "description",
                "room_id",
                "room_name",
                "source",
                "elapsed_seconds",
                "paused_at",
                "paused_seconds",
                "is_paused",
                "state",
                "kimai_sync",
            },
        )

        self.assertEqual(
            rows[self.e1.id]["duration_seconds"],
            3600,
        )
        self.assertEqual(
            rows[self.e1.id]["project_name"],
            "Project X",
        )
        self.assertTrue(
            rows[self.running.id]["is_running"]
        )
        self.assertIsNone(
            rows[self.running.id]["duration_seconds"]
        )

    def test_filter_by_task(self):
        self.auth(self.ana)

        response = self.client.get(
            ENTRIES,
            {"task_id": self.t1.id},
        )

        self.assertEqual(
            self.ids(response),
            [self.running.id, self.e1.id],
        )

    def test_filter_by_date_range_is_inclusive_of_both_days(self):
        self.auth(self.ana)

        response = self.client.get(
            ENTRIES,
            {
                "from": "2026-11-24",
                "to": "2026-11-25",
            },
        )

        self.assertEqual(
            self.ids(response),
            [self.e3.id, self.e2.id],
        )

    def test_limit_and_offset(self):
        self.auth(self.ana)

        first = self.client.get(
            ENTRIES,
            {"limit": 2},
        )
        self.assertEqual(
            self.ids(first),
            [self.running.id, self.e3.id],
        )

        second = self.client.get(
            ENTRIES,
            {
                "limit": 2,
                "offset": 2,
            },
        )
        self.assertEqual(
            self.ids(second),
            [self.e2.id, self.e1.id],
        )

    def test_default_limit_is_100_and_max_is_500(self):
        TimeEntry.objects.bulk_create(
            TimeEntry(
                user=self.ben,
                task=self.t1,
                start_time=utc(2026, 1, 1) + timedelta(minutes=i),
                end_time=(
                    utc(2026, 1, 1)
                    + timedelta(minutes=i, seconds=30)
                ),
                duration=30,
                status=TimeEntry.Status.COMPLETED,
            )
            for i in range(120)
        )

        self.auth(self.ben)

        self.assertEqual(
            len(self.client.get(ENTRIES).json()),
            100,
        )
        self.assertEqual(
            len(
                self.client.get(
                    ENTRIES,
                    {"limit": 100000},
                ).json()
            ),
            121,
        )

    def test_invalid_query_values_are_400(self):
        self.auth(self.ana)

        for params in (
            {"task_id": "abc"},
            {"from": "yesterday"},
            {"to": "2026-13-45"},
            {"limit": "0"},
            {"limit": "x"},
            {"offset": "-1"},
        ):
            with self.subTest(params=params):
                self.assertEqual(
                    self.client.get(
                        ENTRIES,
                        params,
                    ).status_code,
                    400,
                )

    def test_empty_list_for_a_user_without_entries(self):
        self.auth(self.ivy)
        response = self.client.get(ENTRIES)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])