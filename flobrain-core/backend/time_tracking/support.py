"""
Shared fixtures for the time_tracking tests.

The world built in setUp is deliberately small so every report number in the
tests can be computed by hand:

- Team "Alpha": lead, ana (member), ben (member), ivy (intern).
- Team "Beta": owned by an outsider; used to prove other teams' hours are
  excluded from Alpha's report.
- Alpha board with tasks t1 "Build API" and t2 "Review PR".
- ana's personal board with one task, p1 "Write spec".
- Projects: X and Y belong to Alpha, Z belongs to Beta.
"""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.test import TestCase
from rest_framework.test import APIClient

from projects.models import Project
from tasks.models import Board, Task
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import User

from .models import TimeEntry

UTC = dt_timezone.utc


def utc(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


class TimeTrackingTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.lead = self.make_user("lead")
        self.ana = self.make_user("ana")
        self.ben = self.make_user("ben")
        self.ivy = self.make_user("ivy")
        self.outsider = self.make_user("outsider")

        self.alpha = Team.objects.create(name="Alpha", created_by=self.lead)
        TeamMember.objects.create(team=self.alpha, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.alpha, user=self.ana, role="member")
        TeamMember.objects.create(team=self.alpha, user=self.ben, role="member")
        TeamMember.objects.create(team=self.alpha, user=self.ivy, role="intern")

        self.beta = Team.objects.create(name="Beta", created_by=self.outsider)
        TeamMember.objects.create(
            team=self.beta, user=self.outsider, role="lead"
        )

        self.alpha_board = Board.objects.create(
            name="Alpha Board",
            board_type=Board.BOARD_TYPE_TEAM,
            team=self.alpha,
        )
        self.beta_board = Board.objects.create(
            name="Beta Board",
            board_type=Board.BOARD_TYPE_TEAM,
            team=self.beta,
        )
        self.ana_board = Board.objects.create(
            name="Personal Board",
            board_type=Board.BOARD_TYPE_PERSONAL,
            owner=self.ana,
        )

        self.t1 = Task.objects.create(
            title="Build API", board=self.alpha_board, created_by=self.lead
        )
        self.t2 = Task.objects.create(
            title="Review PR", board=self.alpha_board, created_by=self.lead
        )
        self.p1 = Task.objects.create(
            title="Write spec", board=self.ana_board, created_by=self.ana
        )
        self.beta_task = Task.objects.create(
            title="Beta task", board=self.beta_board, created_by=self.outsider
        )

        self.proj_x = Project.objects.create(name="Project X", team=self.alpha)
        self.proj_y = Project.objects.create(name="Project Y", team=self.alpha)
        self.proj_z = Project.objects.create(name="Project Z", team=self.beta)

    @staticmethod
    def make_user(name):
        return User.objects.create(
            username=name,
            email=f"{name}@example.com",
            password_hash="not-used",
        )

    def auth(self, user):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}"
        )

    @staticmethod
    def make_entry(user, task, started_at, seconds=None, project=None):
        """Create an entry; seconds=None creates a still-running timer."""
        if seconds is None:
            stopped_at = None
        else:
            stopped_at = started_at + timedelta(seconds=seconds)
        return TimeEntry.objects.create(
            user=user,
            task=task,
            project=project,
            started_at=started_at,
            stopped_at=stopped_at,
            duration_seconds=seconds,
        )
