from datetime import date, datetime, timezone as dt_timezone
from unittest.mock import patch

from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase, override_settings
from django.test.utils import CaptureQueriesContext

from teams.models import TeamMember

from .goals import goal_percent, goal_status
from .models import TimeGoal
from .support import TimeTrackingTestCase, utc

URL = "/api/time/goals/"
HOUR = 3600


class GoalStatusTests(SimpleTestCase):
    """A ten-day goal of ten hours, 1-10 June 2026."""

    def status(self, hours, today):
        return goal_status(
            hours * HOUR, 10, date(2026, 6, 1), date(2026, 6, 10), today
        )

    def test_reaching_the_target_is_completed(self):
        self.assertEqual(self.status(10, date(2026, 6, 2)), "completed")

    def test_passing_the_target_after_the_end_is_completed(self):
        self.assertEqual(self.status(12, date(2026, 7, 1)), "completed")

    def test_twenty_percent_done_with_sixty_percent_gone_is_at_risk(self):
        self.assertEqual(self.status(2, date(2026, 6, 7)), "at_risk")

    def test_progress_equal_to_time_passed_is_on_track(self):
        self.assertEqual(self.status(6, date(2026, 6, 7)), "on_track")

    def test_first_day_with_nothing_tracked_is_on_track(self):
        self.assertEqual(self.status(0, date(2026, 6, 1)), "on_track")

    def test_goal_that_has_not_started_is_on_track(self):
        self.assertEqual(self.status(0, date(2026, 5, 1)), "on_track")

    def test_unfinished_goal_after_its_end_is_at_risk(self):
        self.assertEqual(self.status(9, date(2026, 6, 11)), "at_risk")

    def test_one_second_short_is_not_completed_or_shown_as_100(self):
        seconds = 10 * HOUR - 1
        self.assertEqual(
            goal_status(
                seconds, 10, date(2026, 6, 1), date(2026, 6, 10), date(2026, 6, 9)
            ),
            "on_track",
        )
        self.assertEqual(goal_percent(seconds, 10), 99.9)

    def test_percent_can_pass_100(self):
        self.assertEqual(goal_percent(15 * HOUR, 10), 150.0)


class GoalAPITestCase(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        self.auth(self.ana)

    def payload(self, **extra):
        return {
            "title": "Ship it",
            "scope": "general",
            "target_hours": 10,
            "start_date": "2026-06-01",
            "end_date": "2026-06-10",
            **extra,
        }

    def post(self, **extra):
        return self.client.post(URL, self.payload(**extra), format="json")

    def make_goal(self, user=None, **extra):
        values = {
            "title": "Goal",
            "scope": "general",
            "target_hours": 10,
            "start_date": date(2026, 6, 1),
            "end_date": date(2026, 6, 10),
            **extra,
        }
        return TimeGoal.objects.create(user=user or self.ana, **values)

    def patch_goal(self, goal, **data):
        return self.client.patch(f"{URL}{goal.pk}/", data, format="json")

    def assert_error(self, response, field):
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn(field, response.data)


class GoalCrudTests(GoalAPITestCase):
    def test_create_returns_the_goal_with_its_progress(self):
        response = self.post(note="Weekly target")
        self.assertEqual(response.status_code, 201, response.data)
        goal = TimeGoal.objects.get()
        self.assertEqual(goal.user, self.ana)
        self.assertEqual(
            set(response.data),
            {
                "id", "title", "scope", "project_id", "project_name",
                "task_id", "task_title", "target_hours", "start_date",
                "end_date", "note", "created_at", "tracked_hours",
                "percent", "status",
            },
        )
        self.assertEqual(response.data["target_hours"], 10.0)
        self.assertEqual(response.data["tracked_hours"], 0)
        self.assertEqual(response.data["percent"], 0)

    def test_create_project_and_task_goals(self):
        project = self.post(scope="project", project_id=self.proj_x.id)
        self.assertEqual(project.status_code, 201, project.data)
        self.assertEqual(project.data["project_name"], "Project X")
        task = self.post(scope="task", task_id=self.p1.id)
        self.assertEqual(task.status_code, 201, task.data)
        self.assertEqual(task.data["task_title"], "Write spec")

    def test_patch_changes_only_the_given_fields(self):
        goal = self.make_goal(note="keep")
        response = self.patch_goal(goal, title="Renamed", target_hours="2.5")
        self.assertEqual(response.status_code, 200, response.data)
        goal.refresh_from_db()
        self.assertEqual((goal.title, goal.note), ("Renamed", "keep"))
        self.assertEqual(response.data["target_hours"], 2.5)

    def test_patch_scope_drops_the_link_that_no_longer_applies(self):
        goal = self.make_goal(scope="project", project=self.proj_x)
        response = self.patch_goal(goal, scope="task", task_id=self.t1.id)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["project_id"])
        response = self.patch_goal(goal, scope="general")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["task_id"])

    def test_delete(self):
        goal = self.make_goal()
        self.assertEqual(self.client.delete(f"{URL}{goal.pk}/").status_code, 204)
        self.assertFalse(TimeGoal.objects.exists())


class GoalValidationTests(GoalAPITestCase):
    def test_end_before_start(self):
        self.assert_error(self.post(end_date="2026-05-31"), "end_date")

    def test_one_day_goal_is_allowed(self):
        self.assertEqual(self.post(end_date="2026-06-01").status_code, 201)

    def test_patch_is_checked_against_the_stored_start(self):
        goal = self.make_goal()
        self.assert_error(self.patch_goal(goal, end_date="2026-05-31"), "end_date")

    def test_target_hours_out_of_range(self):
        for value in (0, -1, 1000.01, 5000, "NaN", "abc"):
            with self.subTest(value=value):
                self.assert_error(self.post(target_hours=value), "target_hours")

    def test_target_hours_limits_are_allowed(self):
        for value in ("0.01", 1000):
            with self.subTest(value=value):
                self.assertEqual(self.post(target_hours=value).status_code, 201)

    def test_required_fields(self):
        for field in ("title", "scope", "target_hours", "start_date", "end_date"):
            with self.subTest(field=field):
                data = self.payload()
                del data[field]
                self.assert_error(self.client.post(URL, data, format="json"), field)

    def test_blank_title_and_unknown_scope(self):
        self.assert_error(self.post(title="   "), "title")
        self.assert_error(self.post(scope="team"), "scope")

    def test_link_must_match_the_scope(self):
        self.assert_error(self.post(scope="project"), "project_id")
        self.assert_error(self.post(scope="task"), "task_id")
        self.assert_error(self.post(project_id=self.proj_x.id), "project_id")
        self.assert_error(
            self.post(scope="project", project_id=self.proj_x.id, task_id=self.t1.id),
            "task_id",
        )

    def test_patch_cannot_remove_the_required_link(self):
        goal = self.make_goal(scope="project", project=self.proj_x)
        self.assert_error(self.patch_goal(goal, project_id=None), "project_id")
        self.assert_error(self.patch_goal(goal, scope="task"), "task_id")

    def test_database_rejects_a_link_that_does_not_match_the_scope(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_goal(scope="general", project=self.proj_x)


class GoalAccessTests(GoalAPITestCase):
    def test_sign_in_is_required(self):
        goal = self.make_goal()
        self.client.credentials()
        detail = f"{URL}{goal.pk}/"
        for response in (
            self.client.get(URL),
            self.client.post(URL, self.payload(), format="json"),
            self.client.patch(detail, {"title": "x"}, format="json"),
            self.client.delete(detail),
        ):
            self.assertEqual(response.status_code, 401)

    def test_inaccessible_or_missing_project_or_task_is_404(self):
        for extra in (
            {"scope": "project", "project_id": self.proj_z.id},
            {"scope": "project", "project_id": 999999},
            {"scope": "task", "task_id": self.beta_task.id},
            {"scope": "task", "task_id": 999999},
        ):
            with self.subTest(extra=extra):
                self.assertEqual(self.post(**extra).status_code, 404)
        self.assertFalse(TimeGoal.objects.exists())

    def test_patch_to_an_inaccessible_project_is_404(self):
        goal = self.make_goal(scope="project", project=self.proj_x)
        response = self.patch_goal(goal, project_id=self.proj_z.id)
        self.assertEqual(response.status_code, 404)
        goal.refresh_from_db()
        self.assertEqual(goal.project, self.proj_x)

    def test_goal_stays_editable_after_leaving_the_team(self):
        goal = self.make_goal(scope="project", project=self.proj_x)
        TeamMember.objects.filter(user=self.ana).delete()
        self.assertEqual(self.patch_goal(goal, title="Mine").status_code, 200)

    def test_list_shows_only_my_goals(self):
        mine = self.make_goal()
        self.make_goal(user=self.ben)
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([goal["id"] for goal in response.data], [mine.pk])

    def test_another_users_goal_is_404(self):
        goal = self.make_goal(user=self.ben)
        self.assertEqual(self.patch_goal(goal, title="Hacked").status_code, 404)
        self.assertEqual(
            self.client.delete(f"{URL}{goal.pk}/").status_code, 404
        )
        goal.refresh_from_db()
        self.assertEqual(goal.title, "Goal")


class GoalProgressTests(GoalAPITestCase):
    def tracked(self):
        return {
            goal["title"]: goal["tracked_hours"]
            for goal in self.client.get(URL).data
        }

    def test_each_scope_counts_its_own_entries(self):
        self.make_goal(title="general")
        self.make_goal(title="x", scope="project", project=self.proj_x)
        self.make_goal(title="t1", scope="task", task=self.t1)
        day = utc(2026, 6, 5, 9)
        self.make_entry(self.ana, self.t1, day, HOUR, project=self.proj_x)
        self.make_entry(self.ana, self.t1, day, 2 * HOUR)
        self.make_entry(self.ana, self.t2, day, 4 * HOUR, project=self.proj_x)
        self.make_entry(self.ana, None, day, 8 * HOUR)
        self.assertEqual(self.tracked(), {"general": 15.0, "x": 5.0, "t1": 3.0})

    def test_running_entries_and_other_users_are_not_counted(self):
        self.make_goal(title="general")
        self.make_goal(title="t1", scope="task", task=self.t1)
        day = utc(2026, 6, 5, 9)
        self.make_entry(self.ana, self.t1, day)
        self.make_entry(self.ben, self.t1, day, HOUR)
        self.assertEqual(self.tracked(), {"general": 0, "t1": 0})

    def test_first_and_last_days_are_included(self):
        self.make_goal(title="general")
        for start in (
            utc(2026, 5, 31, 23, 59, 59),
            utc(2026, 6, 1),
            utc(2026, 6, 10, 23, 59, 59),
            utc(2026, 6, 11),
        ):
            self.make_entry(self.ana, self.t1, start, HOUR)
        self.assertEqual(self.tracked(), {"general": 2.0})

    @override_settings(REPORT_TIMEZONE="America/New_York")
    def test_days_follow_the_report_timezone(self):
        self.make_goal(title="general")
        # 1 June starts at 04:00 UTC in New York.
        self.make_entry(self.ana, self.t1, utc(2026, 6, 1, 3), HOUR)
        self.make_entry(self.ana, self.t1, utc(2026, 6, 11, 3), 2 * HOUR)
        self.assertEqual(self.tracked(), {"general": 2.0})

    def test_statuses_in_the_response(self):
        self.make_goal(title="done", target_hours=2)
        self.make_goal(title="late", target_hours=10)
        self.make_goal(title="fine", target_hours=3)
        self.make_entry(self.ana, self.t1, utc(2026, 6, 2, 9), 2 * HOUR)
        now = datetime(2026, 6, 7, 12, tzinfo=dt_timezone.utc)
        with patch("time_tracking.goals.timezone.now", return_value=now):
            goals = {g["title"]: g for g in self.client.get(URL).data}
        self.assertEqual(goals["done"]["status"], "completed")
        self.assertEqual(goals["late"]["status"], "at_risk")
        self.assertEqual(goals["late"]["percent"], 20.0)
        self.assertEqual(goals["fine"]["status"], "on_track")

    def test_query_count_does_not_grow_with_the_number_of_goals(self):
        self.make_goal(scope="project", project=self.proj_x)
        self.make_entry(
            self.ana, self.t1, utc(2026, 6, 5, 9), HOUR, project=self.proj_x
        )
        with CaptureQueriesContext(connection) as one_goal:
            self.assertEqual(len(self.client.get(URL).data), 1)

        for number in range(19):
            if number % 2:
                self.make_goal(scope="task", task=self.t1)
            else:
                self.make_goal(scope="project", project=self.proj_y)
        with self.assertNumQueries(len(one_goal)):
            self.assertEqual(len(self.client.get(URL).data), 20)

        goal_queries = [
            q["sql"] for q in one_goal if "time_goals" in q["sql"]
        ]
        self.assertEqual(len(goal_queries), 1)

    def test_deleting_a_project_deletes_its_goals(self):
        self.make_goal(scope="project", project=self.proj_x)
        self.make_goal(title="other")
        self.proj_x.delete()
        self.assertEqual(
            list(TimeGoal.objects.values_list("title", flat=True)), ["other"]
        )
