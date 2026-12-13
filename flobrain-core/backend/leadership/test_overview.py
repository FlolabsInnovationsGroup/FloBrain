"""Leaderboard/dashboard additions: team health, intern overview, milestones, intern row fields, activity clocks."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from activity.models import ActivityLog
from projects.models import Project, ProjectMilestone
from tasks.models import Board, Task
from teams.health import team_health
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from users.jwt_utils import make_access_token
from users.models import User


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x")


class OverviewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.idle = make_user("idle")
        self.team = Team.objects.create(name="Platform", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        TeamMember.objects.create(team=self.team, user=self.idle, role="intern")
        second = Team.objects.create(name="Second", created_by=self.lead)
        TeamMember.objects.create(team=second, user=self.lead, role="lead")
        TeamMember.objects.create(team=second, user=self.intern, role="intern")
        self.board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        self.today = timezone.localdate()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.lead.id))}")

    def test_team_health_rules(self):
        self.assertEqual(team_health(self.team), "on_track")
        Task.objects.create(title="late", board=self.board, created_by=self.lead,
                            due_date=self.today - timedelta(days=1))
        self.assertEqual(team_health(self.team), "at_risk")
        Task.objects.create(title="stuck", board=self.board, created_by=self.lead, status=Task.STATUS_BLOCKED)
        self.assertEqual(team_health(self.team), "blocked")  # 1 of 2 open tasks blocked

    def test_team_detail_has_status(self):
        data = self.client.get(f"/api/teams/{self.team.id}/").json()
        self.assertEqual((data["status"], data["status_label"]), ("on_track", "On track"))

    def test_summary_overview_lists(self):
        now = timezone.now()
        TimeEntry.objects.create(user=self.intern, start_time=now - timedelta(hours=5),
                                 end_time=now - timedelta(hours=1), duration=4 * 3600, status="completed")
        Task.objects.create(title="t", board=self.board, created_by=self.lead, assigned_to=self.intern)
        project = Project.objects.create(name="API", team=self.team, created_by=self.lead,
                                         target_date=self.today + timedelta(days=20))
        ProjectMilestone.objects.create(project=project, label="Beta", progress=40,
                                        target_date=self.today + timedelta(days=5))
        ProjectMilestone.objects.create(project=project, label="Done one", progress=100,
                                        target_date=self.today + timedelta(days=3))

        data = self.client.get("/api/leadership/summary/").json()
        self.assertEqual({t["name"] for t in data["teams"]}, {"Platform", "Second"})
        interns = {i["name"]: i for i in data["interns"]}
        self.assertEqual(len(data["interns"]), 2)  # intern counted once despite two teams
        self.assertEqual(interns["intern"]["tasks"], 1)
        self.assertEqual(interns["intern"]["progress"], 10)  # 4h of 40h
        self.assertEqual(interns["intern"]["status"], "Active")
        self.assertEqual(interns["idle"]["status"], "Away")
        self.assertEqual([(m["type"], m.get("milestone")) for m in data["milestones"]],
                         [("Milestone", "Beta"), ("Deadline", None)])

    def test_intern_rows_have_unique_keys(self):
        rows = self.client.get("/api/interns/").json()
        keys = [r["row_key"] for r in rows]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(rows), 3)  # intern appears once per team
        self.assertTrue(all(r["weekly_target_hours"] == 40 for r in rows))

    def test_activity_rows_have_clock_times(self):
        start = timezone.now() - timedelta(hours=1)
        ActivityLog.objects.create(actor=self.lead, actor_name="lead", team=self.team,
                                   activity_type="time_logged", started_at=start,
                                   ended_at=start + timedelta(minutes=30), minutes=30)
        row = self.client.get("/api/activity/").json()["results"][0]
        self.assertEqual(row["start_clock"], timezone.localtime(start).strftime("%H:%M:%S"))
        self.assertRegex(row["end_clock"], r"^\d{2}:\d{2}:\d{2}$")
