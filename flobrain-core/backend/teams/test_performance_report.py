
from django.test import TestCase
from rest_framework.test import APIClient

from activity.models import ActivityLog
from teams.models import Team, TeamMember
from tasks.models import Board, Task
from users.jwt_utils import make_access_token
from users.models import User


def performance_url(team_id):
    return f"/api/teams/{team_id}/performance-report/"


class TeamPerformanceReportTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.lead = self.make_user("lead")
        self.member = self.make_user("member")
        self.stranger = self.make_user("stranger")

        self.team = Team.objects.create(
            name="Alpha Team",
            created_by=self.lead,
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.lead,
            role="lead",
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.member,
            role="member",
        )

        self.board = Board.objects.create(
            name="Alpha Team Board",
            board_type=Board.BOARD_TYPE_TEAM,
            team=self.team,
        )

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

    def unauth(self):
        self.client.credentials()

    def create_task(self, title, status=Task.STATUS_TODO):
        return Task.objects.create(
            title=title,
            board=self.board,
            created_by=self.lead,
            status=status,
        )

    def test_requires_authentication(self):
        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_returns_401(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer invalid-token"
        )

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 401)

    def test_missing_team_returns_404(self):
        self.auth(self.member)

        response = self.client.get(performance_url(999999))

        self.assertEqual(response.status_code, 404)

    def test_non_member_cannot_view_report(self):
        self.auth(self.stranger)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 404)

    def test_team_member_can_view_report(self):
        self.auth(self.member)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["room"]["id"], self.team.id)
        self.assertEqual(response.data["room"]["name"], self.team.name)

    def test_report_returns_correct_task_statistics(self):
        self.create_task("Completed task", Task.STATUS_DONE)
        self.create_task("Completed task 2", Task.STATUS_DONE)
        self.create_task("In progress task", Task.STATUS_IN_PROGRESS)
        self.create_task("Blocked task", Task.STATUS_BLOCKED)
        self.create_task("Todo task", Task.STATUS_TODO)

        self.auth(self.lead)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 200)

        overview = response.data["overview"]

        self.assertEqual(overview["total_tasks"], 5)
        self.assertEqual(overview["completed_tasks"], 2)
        self.assertEqual(overview["in_progress_tasks"], 1)
        self.assertEqual(overview["blocked_tasks"], 1)
        self.assertEqual(overview["completion_percentage"], 40)

    def test_empty_team_has_zero_completion_percentage(self):
        self.auth(self.lead)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 200)

        overview = response.data["overview"]

        self.assertEqual(overview["total_tasks"], 0)
        self.assertEqual(overview["completed_tasks"], 0)
        self.assertEqual(overview["completion_percentage"], 0)

    def test_personal_board_tasks_are_not_counted(self):
        personal_board = Board.objects.create(
            name="Personal Board",
            board_type=Board.BOARD_TYPE_PERSONAL,
            owner=self.lead,
        )

        Task.objects.create(
            title="Personal completed task",
            board=personal_board,
            created_by=self.lead,
            status=Task.STATUS_DONE,
        )

        self.auth(self.lead)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 200)

        overview = response.data["overview"]

        self.assertEqual(overview["total_tasks"], 0)
        self.assertEqual(overview["completed_tasks"], 0)

    def test_activity_statistics_are_returned(self):
        ActivityLog.objects.create(
            team=self.team,
            actor=self.lead,
            activity_type="task_completed",
            target_type="task",
            target_id="1",
            details={},
        )

        ActivityLog.objects.create(
            team=self.team,
            actor=self.member,
            activity_type="task_assigned",
            target_type="task",
            target_id="2",
            details={},
        )

        ActivityLog.objects.create(
            team=self.team,
            actor=self.member,
            activity_type="comment_added",
            target_type="task",
            target_id="2",
            details={},
        )

        self.auth(self.member)

        response = self.client.get(performance_url(self.team.id))

        self.assertEqual(response.status_code, 200)

        activity = response.data["activity"]

        self.assertEqual(activity["total"], 3)
        self.assertEqual(activity["task_completed"], 1)
        self.assertEqual(activity["task_assigned"], 1)
        self.assertEqual(activity["comment_added"], 1)
        self.assertEqual(activity["progress_update"], 0)
