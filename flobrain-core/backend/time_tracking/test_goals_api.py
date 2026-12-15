"""
Tests for /api/time/goals/ (scope-based goals).

Progress counts completed TimeEntry rows whose start day, in the report time
zone, falls inside the goal's inclusive start_date/end_date range. Status uses
the share of that range which has passed:

    elapsed = (today - start_date).days / ((end_date - start_date).days + 1)

Dates are relative to `today()` so the tests do not depend on the wall clock.
"""
from datetime import timedelta

from django.test import override_settings
from rest_framework import status

from .goals import today
from .models import TimeEntry, TimeGoal
from .support import TimeTrackingTestCase, utc

GOALS = "/api/time/goals/"


def at(day, hour=9):
    return utc(day.year, day.month, day.day, hour)


@override_settings(REPORT_TIMEZONE="UTC")
class GoalAPITestCase(TimeTrackingTestCase):
    def setUp(self):
        super().setUp()
        self.day = today()

    def payload(self, **overrides):
        data = {
            "title": "Ship goals API",
            "scope": "general",
            "target_hours": 10,
            "start_date": self.day.isoformat(),
            "end_date": (self.day + timedelta(days=4)).isoformat(),
            "note": "Focus time",
        }
        data.update(overrides)
        return data

    def create_goal(self, expected=status.HTTP_201_CREATED, user=None, **overrides):
        self.auth(user or self.ana)
        response = self.client.post(GOALS, self.payload(**overrides), format="json")
        self.assertEqual(response.status_code, expected, response.data)
        return response

    def model_goal(self, user=None, **overrides):
        values = {
            "user": user or self.ana,
            "title": "Goal",
            "scope": TimeGoal.SCOPE_GENERAL,
            "target_hours": 10,
            "start_date": self.day,
            "end_date": self.day + timedelta(days=4),
            "note": "",
        }
        values.update(overrides)
        return TimeGoal.objects.create(**values)

    def list_goals(self, user=None):
        self.auth(user or self.ana)
        response = self.client.get(GOALS)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()

    def only_goal(self, user=None):
        rows = self.list_goals(user)
        self.assertEqual(len(rows), 1)
        return rows[0]


class GoalCRUDTests(GoalAPITestCase):
    def test_requires_authentication(self):
        goal = self.model_goal()

        self.assertEqual(self.client.get(GOALS).status_code, 401)
        self.assertEqual(self.client.post(GOALS, {}, format="json").status_code, 401)
        self.assertEqual(
            self.client.patch(
                f"{GOALS}{goal.id}/", {"title": "Nope"}, format="json"
            ).status_code,
            401,
        )
        self.assertEqual(self.client.delete(f"{GOALS}{goal.id}/").status_code, 401)

    def test_create_general_goal_returns_flat_progress(self):
        body = self.create_goal(title="Read docs", target_hours=4.5).json()

        self.assertEqual(body["title"], "Read docs")
        self.assertEqual(body["scope"], "general")
        self.assertIsNone(body["project_id"])
        self.assertIsNone(body["task_id"])
        self.assertEqual(body["target_hours"], 4.5)
        self.assertEqual(body["note"], "Focus time")
        self.assertEqual(body["tracked_hours"], 0)
        self.assertEqual(body["percent"], 0)
        self.assertEqual(body["status"], "on_track")
        self.assertIn("created_at", body)
        self.assertIn("start_date", body)
        self.assertIn("end_date", body)

    def test_create_project_and_task_goals(self):
        project = self.create_goal(
            scope="project", project_id=self.proj_x.pk
        ).json()
        self.assertEqual(project["project_id"], self.proj_x.pk)
        self.assertEqual(project["project_name"], self.proj_x.name)
        self.assertIsNone(project["task_id"])

        task = self.create_goal(scope="task", task_id=self.t1.pk).json()
        self.assertEqual(task["task_id"], self.t1.pk)
        self.assertEqual(task["task_title"], self.t1.title)
        self.assertIsNone(task["project_id"])

    def test_scope_is_inferred_when_omitted(self):
        data = self.payload()
        data.pop("scope")
        data["project_id"] = self.proj_x.pk

        self.auth(self.ana)
        response = self.client.post(GOALS, data, format="json")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.json()["scope"], "project")

    def test_list_returns_only_the_users_goals_as_a_flat_array(self):
        mine = self.model_goals()

        self.auth(self.ana)
        response = self.client.get(GOALS)
        body = response.json()

        self.assertIsInstance(body, list)
        self.assertEqual([row["id"] for row in body], [str(mine[0].id)])

    def model_goals(self):
        return [
            self.model_goal(user=self.ana, title="Mine"),
            self.model_goal(user=self.ben, title="Bens"),
        ]

    def test_patch_updates_own_goal(self):
        goal = self.model_goal()

        self.auth(self.ana)
        response = self.client.patch(
            f"{GOALS}{goal.id}/",
            {
                "title": "Updated",
                "target_hours": 12,
                "end_date": (self.day + timedelta(days=7)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        body = response.json()
        self.assertEqual(body["title"], "Updated")
        self.assertEqual(body["target_hours"], 12)
        self.assertEqual(
            body["end_date"], (self.day + timedelta(days=7)).isoformat()
        )

    def test_delete_own_goal(self):
        goal = self.model_goal()

        self.auth(self.ana)
        response = self.client.delete(f"{GOALS}{goal.id}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(TimeGoal.objects.filter(pk=goal.pk).exists())

    def test_cannot_see_or_edit_another_users_goal(self):
        other = self.model_goal(user=self.ben, title="Bens")

        self.auth(self.ana)

        patch = self.client.patch(
            f"{GOALS}{other.id}/", {"title": "Stolen"}, format="json"
        )
        delete = self.client.delete(f"{GOALS}{other.id}/")

        self.assertEqual(patch.status_code, 404)
        self.assertEqual(delete.status_code, 404)
        other.refresh_from_db()
        self.assertEqual(other.title, "Bens")


class GoalValidationTests(GoalAPITestCase):
    def assert_error(self, field, value, expected_field):
        response = self.create_goal(
            expected=status.HTTP_400_BAD_REQUEST, **{field: value}
        )
        self.assertIn(expected_field, response.json())
        return response

    def test_end_date_cannot_be_before_start_date(self):
        self.assert_error(
            "end_date",
            (self.day - timedelta(days=2)).isoformat(),
            "end_date",
        )

    def test_end_date_can_equal_start_date(self):
        self.create_goal(
            start_date=self.day.isoformat(),
            end_date=self.day.isoformat(),
        )

    def test_target_hours_must_be_greater_than_zero(self):
        self.assert_error("target_hours", 0, "target_hours")
        self.assert_error("target_hours", -1, "target_hours")

    def test_target_hours_cannot_exceed_1000(self):
        self.assert_error("target_hours", 1000.01, "target_hours")

    def test_target_hours_of_1000_is_allowed(self):
        self.create_goal(target_hours=1000)

    def test_scope_must_match_links(self):
        missing = self.create_goal(
            expected=400, scope="project"
        )
        self.assertIn("project_id", missing.json())

        missing = self.create_goal(expected=400, scope="task")
        self.assertIn("task_id", missing.json())

        general = self.create_goal(
            expected=400, scope="general", project_id=self.proj_x.pk
        )
        self.assertIn("detail", general.json())

    def test_inaccessible_project_and_task_return_404(self):
        self.create_goal(
            expected=404,
            scope="project",
            project_id=self.proj_z.pk,
        )
        self.create_goal(
            expected=404,
            scope="task",
            task_id=self.beta_task.pk,
        )
        self.create_goal(
            expected=404,
            scope="project",
            project_id=999999,
        )
        self.create_goal(
            expected=404,
            scope="task",
            task_id=999999,
        )

    def test_patch_to_inaccessible_project_returns_404(self):
        goal = self.model_goal()

        self.auth(self.ana)
        response = self.client.patch(
            f"{GOALS}{goal.id}/",
            {"scope": "project", "project_id": self.proj_z.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        goal.refresh_from_db()
        self.assertEqual(goal.scope, TimeGoal.SCOPE_GENERAL)

    def test_patch_validates_date_range(self):
        goal = self.model_goal()

        self.auth(self.ana)
        response = self.client.patch(
            f"{GOALS}{goal.id}/",
            {"end_date": (self.day - timedelta(days=1)).isoformat()},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("end_date", response.json())


class GoalTrackingTests(GoalAPITestCase):
    def test_general_goal_counts_all_completed_entries_in_range(self):
        self.model_goal(target_hours=10, end_date=self.day + timedelta(days=2))

        # Counted: 1h on a team task and 0.5h on a personal task.
        self.make_entry(self.ana, self.t1, at(self.day), 3600)
        self.make_entry(self.ana, self.p1, at(self.day, 10), 1800)

        # Not counted: outside the range, running, or another user's entry.
        self.make_entry(self.ana, self.t1, at(self.day - timedelta(days=1)), 7200)
        self.make_entry(self.ana, self.t2, at(self.day, 11))
        self.make_entry(self.ben, self.t1, at(self.day, 12), 9000)

        body = self.only_goal()

        self.assertEqual(body["tracked_hours"], 1.5)
        self.assertEqual(body["percent"], 15.0)

    def test_project_goal_only_counts_that_project(self):
        self.model_goal(
            scope=TimeGoal.SCOPE_PROJECT,
            project=self.proj_x,
            start_date=self.day,
            end_date=self.day + timedelta(days=2),
        )

        self.make_entry(self.ana, self.t1, at(self.day), 3600, project=self.proj_x)
        self.make_entry(self.ana, self.t2, at(self.day, 10), 1800, project=self.proj_y)
        self.make_entry(self.ana, self.t1, at(self.day, 11), 1800)

        self.assertEqual(self.only_goal()["tracked_hours"], 1.0)

    def test_task_goal_only_counts_that_task(self):
        self.model_goal(
            scope=TimeGoal.SCOPE_TASK,
            task=self.t1,
            start_date=self.day,
            end_date=self.day + timedelta(days=2),
        )

        self.make_entry(self.ana, self.t1, at(self.day), 3600, project=self.proj_x)
        self.make_entry(self.ana, self.t1, at(self.day, 10), 1800)
        self.make_entry(self.ana, self.t2, at(self.day, 11), 9000)

        self.assertEqual(self.only_goal()["tracked_hours"], 1.5)

    def test_completed_when_target_is_reached(self):
        self.model_goal(
            target_hours=2,
            start_date=self.day - timedelta(days=1),
            end_date=self.day + timedelta(days=3),
        )
        self.make_entry(self.ana, self.t1, at(self.day - timedelta(days=1)), 7200)

        body = self.only_goal()

        self.assertEqual(body["tracked_hours"], 2.0)
        self.assertEqual(body["percent"], 100.0)
        self.assertEqual(body["status"], "completed")

    def test_on_track_when_progress_beats_elapsed_time(self):
        self.model_goal(
            target_hours=10,
            start_date=self.day - timedelta(days=4),
            end_date=self.day + timedelta(days=1),
        )
        # 4 elapsed days out of 6 (66.7%); 8h of 10 is 80%.
        self.make_entry(self.ana, self.t1, at(self.day - timedelta(days=4)), 8 * 3600)

        body = self.only_goal()

        self.assertEqual(body["percent"], 80.0)
        self.assertEqual(body["status"], "on_track")

    def test_at_risk_when_progress_is_behind_elapsed_time(self):
        self.model_goal(
            target_hours=10,
            start_date=self.day - timedelta(days=4),
            end_date=self.day + timedelta(days=1),
        )
        # 4 elapsed days out of 6 (66.7%); 1h of 10 is 10%.
        self.make_entry(self.ana, self.t1, at(self.day - timedelta(days=4)), 3600)

        body = self.only_goal()

        self.assertEqual(body["percent"], 10.0)
        self.assertEqual(body["status"], "at_risk")

    def test_on_track_before_the_goal_starts(self):
        self.model_goal(
            start_date=self.day + timedelta(days=2),
            end_date=self.day + timedelta(days=5),
        )

        body = self.only_goal()

        self.assertEqual(body["tracked_hours"], 0)
        self.assertEqual(body["status"], "on_track")

    def test_at_risk_after_the_end_date_without_completion(self):
        self.model_goal(
            start_date=self.day - timedelta(days=6),
            end_date=self.day - timedelta(days=2),
        )

        self.assertEqual(self.only_goal()["status"], "at_risk")

    def test_deleted_project_goal_counts_nothing(self):
        goal = self.model_goal(
            scope=TimeGoal.SCOPE_PROJECT,
            project=self.proj_x,
        )
        self.make_entry(self.ana, self.t1, at(self.day), 3600)
        self.proj_x.delete()

        self.assertEqual(self.only_goal()["tracked_hours"], 0)


class GoalQueryCountTests(GoalAPITestCase):
    def test_list_query_count_does_not_grow_with_goal_count(self):
        self.model_goal(title="One")
        self.make_entry(self.ana, self.t1, at(self.day), 3600)

        self.auth(self.ana)
        # Auth user, the goals, and one aggregate for every goal's progress.
        with self.assertNumQueries(3):
            response = self.client.get(GOALS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

        for index in range(12):
            self.model_goal(
                title=f"Goal {index}",
                scope=TimeGoal.SCOPE_PROJECT,
                project=self.proj_x,
            )
            self.make_entry(
                self.ana,
                self.t1,
                at(self.day, 10 + index),
                600,
                project=self.proj_x,
            )

        with self.assertNumQueries(3):
            response = self.client.get(GOALS)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 13)


class LegacyGoalTests(GoalAPITestCase):
    """Deadline and weekly goals created before scope/date ranges keep working."""

    def test_weekly_goal_still_rolls_with_the_week(self):
        self.auth(self.ana)
        created = self.client.post(
            GOALS,
            {
                "title": "Weekly",
                "target_hours": "2",
                "period": "weekly",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertIsNone(created.json()["start_date"])

        self.make_entry(self.ana, self.t1, at(self.day), 7200)
        goal = self.only_goal()

        self.assertEqual(goal["tracked_hours"], 2.0)
        self.assertEqual(goal["status"], "completed")

    def test_deadline_goal_tracks_from_creation(self):
        deadline = self.day + timedelta(days=10)
        self.auth(self.ana)
        created = self.client.post(
            GOALS,
            {
                "title": "Deadline",
                "target_hours": "5",
                "deadline": deadline.isoformat(),
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        body = created.json()
        self.assertEqual(body["status"], "on_track")
        self.assertIsNone(body["start_date"])
        self.assertIsNone(body["end_date"])
        self.assertEqual(body["deadline"], deadline.isoformat())

    def test_target_seconds_stays_in_sync(self):
        goal = self.create_goal(target_hours=2.5).json()
        stored = TimeGoal.objects.get(pk=goal["id"])
        self.assertEqual(stored.target_seconds, 9000)
        self.assertEqual(stored.target_hours, 2.5)
