from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient
from django.test import TestCase

from masterclasses.models import MasterclassAssignment
from notion_sync.models import NotionMasterclass
from tasks.models import Board, Task
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from .models import Badge, Challenge, PointLedger, UserBadge
from .rules import POINTS_MASTERCLASS, POINTS_PER_HOUR, POINTS_TASK_COMPLETED
from .services import award_task, award_time_entry, ledger_total, sync_user


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="x",
    )


class LeaderboardAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.intern = make_user("intern")
        self.lead = make_user("lead")
        self.other = make_user("other")
        self.admin = make_user("admin")
        admin_role, _ = Role.objects.get_or_create(name="admin")
        UserRole.objects.create(user=self.admin, role=admin_role)

        self.team = Team.objects.create(name="UX Design", created_by=self.lead)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        TeamMember.objects.create(team=self.team, user=self.other, role="intern")

        self.board = Board.objects.create(
            name="Team board",
            board_type=Board.BOARD_TYPE_TEAM,
            team=self.team,
        )
        self.badge = Badge.objects.create(
            slug="first-task",
            name="First Task",
            description="Complete 1 task",
            bonus_points=50,
            tier=Badge.TIER_BRONZE,
            goal_type=Badge.GOAL_TASKS,
            goal_target=1,
        )
        today = timezone.now().date()
        self.challenge = Challenge.objects.create(
            slug="task-sprint",
            name="Task Sprint",
            description="Complete 2 tasks",
            bonus_points=80,
            goal_type=Challenge.GOAL_TASKS,
            goal_target=2,
            starts_on=today - timedelta(days=1),
            ends_on=today + timedelta(days=6),
        )

    def auth(self, user=None):
        user = user or self.intern
        token = make_access_token(str(user.id))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def complete_task(self, user=None, title="Write summary"):
        user = user or self.intern
        return Task.objects.create(
            title=title,
            status=Task.STATUS_DONE,
            board=self.board,
            created_by=user,
            assigned_to=user,
            completed_by=user,
            completed_at=timezone.now(),
        )

    def complete_hours(self, user=None, hours=2):
        user = user or self.intern
        end = timezone.now()
        start = end - timedelta(hours=hours)
        return TimeEntry.objects.create(
            user=user,
            start_time=start,
            end_time=end,
            duration=int(hours * 3600),
            status=TimeEntry.Status.COMPLETED,
        )

    def test_endpoints_require_authentication(self):
        for path in (
            "/api/leaderboard/overview/",
            "/api/leaderboard/rankings/",
            "/api/leaderboard/badges/",
            "/api/leaderboard/challenges/",
        ):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 401, path)
            self.assertIn("detail", response.data)
        response = self.client.post("/api/leaderboard/points/", {}, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertIn("detail", response.data)

    def test_new_user_empty_state(self):
        newcomer = make_user("newcomer")
        self.auth(newcomer)

        overview = self.client.get("/api/leaderboard/overview/")
        self.assertEqual(overview.status_code, 200)
        self.assertEqual(overview.data["statCards"][1]["value"], "0")
        self.assertEqual(overview.data["internshipProgress"]["hoursLogged"], 0)
        self.assertEqual(overview.data["badges"]["earnedCount"], 0)

        rankings = self.client.get("/api/leaderboard/rankings/")
        self.assertEqual(rankings.status_code, 200)
        mine = [row for row in rankings.data["rows"] if row["isCurrentUser"]]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["points"], 0)

        badges = self.client.get("/api/leaderboard/badges/")
        self.assertEqual(badges.status_code, 200)
        self.assertEqual(badges.data["earnedCount"], 0)
        self.assertTrue(all(not item["earned"] for item in badges.data["items"]))

        challenges = self.client.get("/api/leaderboard/challenges/")
        self.assertEqual(challenges.status_code, 200)
        sprint = next(
            item for item in challenges.data["challenges"] if item["id"] == "task-sprint"
        )
        self.assertEqual(sprint["current"], 0)
        self.assertEqual(sprint["status"], "active")

    def test_task_completion_awards_points_once(self):
        task = self.complete_task()
        self.assertEqual(
            PointLedger.objects.get(
                user=self.intern, source=PointLedger.SOURCE_TASK, source_key=str(task.id)
            ).points,
            POINTS_TASK_COMPLETED,
        )
        self.assertGreaterEqual(ledger_total(self.intern), POINTS_TASK_COMPLETED + 50)

        badge_awards = PointLedger.objects.filter(
            user=self.intern, source=PointLedger.SOURCE_BADGE
        ).count()
        award_task(task)
        task.save()
        self.assertEqual(
            PointLedger.objects.filter(
                user=self.intern, source=PointLedger.SOURCE_TASK, source_key=str(task.id)
            ).count(),
            1,
        )
        self.assertEqual(
            PointLedger.objects.filter(
                user=self.intern,
                source=PointLedger.SOURCE_BADGE,
                source_key=str(self.badge.id),
            ).count(),
            1,
        )
        self.assertEqual(
            PointLedger.objects.filter(
                user=self.intern, source=PointLedger.SOURCE_BADGE
            ).count(),
            badge_awards,
        )

    def test_time_and_masterclass_awards_are_idempotent(self):
        entry = self.complete_hours(hours=2)
        self.assertEqual(
            PointLedger.objects.get(
                user=self.intern, source=PointLedger.SOURCE_TIME
            ).points,
            2 * POINTS_PER_HOUR,
        )
        award_time_entry(entry)
        entry.save()
        self.assertEqual(
            PointLedger.objects.filter(
                user=self.intern, source=PointLedger.SOURCE_TIME
            ).count(),
            1,
        )

        masterclass = NotionMasterclass.objects.create(
            notion_id="mc-1", name="Design Systems 101"
        )
        assignment = MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=masterclass,
            status=MasterclassAssignment.STATUS_COMPLETED,
            progress=100,
            completed_at=timezone.now(),
        )
        assignment.save()
        self.assertEqual(
            PointLedger.objects.filter(
                user=self.intern, source=PointLedger.SOURCE_MASTERCLASS
            ).count(),
            1,
        )
        self.assertEqual(
            PointLedger.objects.get(
                user=self.intern, source=PointLedger.SOURCE_MASTERCLASS
            ).points,
            POINTS_MASTERCLASS,
        )

    def test_overview_and_rankings_use_ledger_totals(self):
        self.complete_task()
        self.complete_hours(hours=1)
        self.auth()

        overview = self.client.get("/api/leaderboard/overview/")
        self.assertEqual(overview.status_code, 200)
        expected = ledger_total(self.intern)
        self.assertGreaterEqual(expected, POINTS_TASK_COMPLETED + POINTS_PER_HOUR + 50)
        self.assertEqual(
            overview.data["statCards"][1]["value"],
            f"{expected:,}",
        )
        self.assertGreaterEqual(len(overview.data["engagement"]["podium"]), 1)
        self.assertIn("teamRankings", overview.data)
        self.assertIn("tracked", overview.data)
        self.assertIn("learning", overview.data)

        rankings = self.client.get("/api/leaderboard/rankings/?period=term")
        self.assertEqual(rankings.status_code, 200)
        mine = next(row for row in rankings.data["rows"] if row["isCurrentUser"])
        self.assertEqual(mine["points"], expected)
        self.assertIn("pagination", rankings.data)
        self.assertIn("teams", rankings.data)

        week = self.client.get("/api/leaderboard/rankings/?period=week")
        self.assertEqual(week.status_code, 200)
        self.assertEqual(week.data["activePeriodId"], "week")

        bad = self.client.get("/api/leaderboard/rankings/?period=month")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data["detail"], "period must be week or term.")

    def test_badges_and_challenges_include_progress(self):
        self.complete_task()
        self.auth()

        badges = self.client.get("/api/leaderboard/badges/")
        self.assertEqual(badges.status_code, 200)
        item = next(row for row in badges.data["items"] if row["id"] == "first-task")
        self.assertTrue(item["earned"])
        self.assertGreaterEqual(badges.data["earnedCount"], 1)
        self.assertTrue(UserBadge.objects.filter(user=self.intern, badge=self.badge).exists())

        challenges = self.client.get("/api/leaderboard/challenges/")
        self.assertEqual(challenges.status_code, 200)
        challenge = next(
            row for row in challenges.data["challenges"] if row["id"] == "task-sprint"
        )
        self.assertEqual(challenge["current"], 1)
        self.assertEqual(challenge["target"], 2)
        self.assertEqual(challenge["status"], "active")

        self.complete_task(title="Second task")
        sync_user(self.intern)
        challenges = self.client.get("/api/leaderboard/challenges/")
        sprint = next(
            row for row in challenges.data["challenges"] if row["id"] == "task-sprint"
        )
        self.assertEqual(sprint["status"], "completed")

    def test_intern_cannot_post_manual_points(self):
        self.auth(self.intern)
        response = self.client.post(
            "/api/leaderboard/points/",
            {
                "user_id": str(self.other.id),
                "points": 10,
                "reason": "Nice work",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn("detail", response.data)
        self.assertEqual(PointLedger.objects.filter(source=PointLedger.SOURCE_MANUAL).count(), 0)

    def test_lead_can_give_and_remove_points_with_reason(self):
        self.auth(self.lead)
        missing_reason = self.client.post(
            "/api/leaderboard/points/",
            {"user_id": str(self.intern.id), "points": 15},
            format="json",
        )
        self.assertEqual(missing_reason.status_code, 400)
        self.assertEqual(missing_reason.data["detail"], "reason is required.")

        given = self.client.post(
            "/api/leaderboard/points/",
            {
                "user_id": str(self.intern.id),
                "points": 15,
                "reason": "Helped a teammate",
            },
            format="json",
        )
        self.assertEqual(given.status_code, 201)
        self.assertEqual(given.data["points"], 15)

        removed = self.client.post(
            "/api/leaderboard/points/",
            {
                "user_id": str(self.intern.id),
                "points": -5,
                "reason": "Correction",
            },
            format="json",
        )
        self.assertEqual(removed.status_code, 201)
        self.assertEqual(ledger_total(self.intern), 10)

    def test_admin_can_adjust_points(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/leaderboard/points/",
            {
                "user_id": str(self.intern.id),
                "points": 20,
                "reason": "Admin bonus",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
