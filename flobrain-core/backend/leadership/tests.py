"""BE-09 leadership summary and BE-11 intern dashboard (FloBrain + Notion data)."""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from calendar_app.models import Todo
from masterclasses.models import MasterclassAssignment
from notion_sync.models import (
    NotionMasterclass,
    NotionMasterclassTeam,
    NotionMember,
    NotionMemberTeam,
    NotionTask,
    NotionTaskPerson,
    NotionTaskTeam,
    NotionTeam,
)
from projects.models import Project
from tasks.models import Board, Task
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from users.jwt_utils import make_access_token
from users.models import User, UserProfile

NOTION_TEAM = "2a2a1576-9551-80ec-bf33-d12fa39040ee"


def make_user(name):
    return User.objects.create(username=name, email=f"{name}@example.test", password_hash="x", email_verified_at=timezone.now())


class Base(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.member = make_user("member")
        self.team = Team.objects.create(name="Backend", created_by=self.lead, notion_team_id=NOTION_TEAM)
        TeamMember.objects.create(team=self.team, user=self.lead, role="lead")
        TeamMember.objects.create(team=self.team, user=self.intern, role="intern")
        TeamMember.objects.create(team=self.team, user=self.member, role="member")
        self.board = Board.objects.create(name="B", board_type=Board.BOARD_TYPE_TEAM, team=self.team)
        self.today = timezone.localdate()

        NotionTeam.objects.create(notion_id=NOTION_TEAM, name="Backend", masterclass_count=4)

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def notion_task(self, nid, status, email=None, team=True, **fields):
        task = NotionTask.objects.create(notion_id=nid, title=f"N {nid[-2:]}", status=status,
                                         created_time=timezone.now(), **fields)
        if team:
            NotionTaskTeam.objects.create(task=task, team_notion_id=NOTION_TEAM)
        if email:
            NotionTaskPerson.objects.create(task=task, email=email, relation="assignee")
        return task


class LeadershipSummaryTests(Base):
    URL = "/api/leadership/summary/"

    def test_access_rules(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)
        self.auth(self.member)
        self.assertEqual(self.client.get(self.URL).status_code, 403)
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.URL).status_code, 200)
        self.assertEqual(self.client.get(self.URL, {"team_id": "abc"}).status_code, 400)
        self.assertEqual(self.client.get(self.URL, {"team_id": 99999}).status_code, 404)

    def test_numbers_merge_flobrain_and_notion(self):
        now = timezone.now()
        done = Task.objects.create(title="Done", board=self.board, created_by=self.lead,
                                   status=Task.STATUS_DONE)
        Task.objects.filter(id=done.id).update(completed_at=now)
        Task.objects.create(title="Todo", board=self.board, created_by=self.lead)
        Task.objects.create(title="Stuck", board=self.board, created_by=self.lead, status=Task.STATUS_BLOCKED)
        Project.objects.create(name="API", team=self.team, created_by=self.lead,
                               target_date=self.today + timedelta(days=10))
        Project.objects.create(name="Old", team=self.team, created_by=self.lead, status="completed")

        self.notion_task("00000000-0000-0000-0000-000000000001", "Done", done_at=now)
        self.notion_task("00000000-0000-0000-0000-000000000002", "In Progress")
        self.notion_task("00000000-0000-0000-0000-000000000003", "On Hold")
        self.notion_task("00000000-0000-0000-0000-000000000004", "Archived")
        self.notion_task("00000000-0000-0000-0000-000000000005", "In Progress", team=False)

        notion_intern = NotionMember.objects.create(
            notion_id="00000000-0000-0000-0000-0000000000a1", email="other@example.test", role="Intern")
        NotionMemberTeam.objects.create(member=notion_intern, team_notion_id=NOTION_TEAM)
        linked = NotionMember.objects.create(
            notion_id="00000000-0000-0000-0000-0000000000a2", email="intern@example.test",
            role="Intern", user=self.intern)
        NotionMemberTeam.objects.create(member=linked, team_notion_id=NOTION_TEAM)

        self.auth(self.lead)
        data = self.client.get(self.URL).json()
        self.assertEqual(data["total_interns"], {"total": 2, "sources": {"flobrain": 1, "notion": 1}})
        self.assertEqual(data["active_projects"], 1)
        self.assertEqual(data["tasks_completed_this_week"]["sources"], {"flobrain": 1, "notion": 1})
        self.assertEqual(data["pending_tasks"]["sources"], {"flobrain": 2, "notion": 2})
        self.assertEqual(data["project_blockers"]["sources"], {"flobrain": 1, "notion": 1})
        self.assertEqual([m["project_name"] for m in data["milestones"]], ["API"])
        sources = {t["source"] for t in data["new_tasks"]}
        self.assertEqual(sources, {"flobrain", "notion"})
        self.assertEqual(data["scope"]["teams"][0]["notion_linked"], True)

    def test_only_led_teams_are_counted(self):
        other_lead = make_user("otherlead")
        other = Team.objects.create(name="Other", created_by=other_lead)
        TeamMember.objects.create(team=other, user=other_lead, role="lead")
        other_board = Board.objects.create(name="O", board_type=Board.BOARD_TYPE_TEAM, team=other)
        Task.objects.create(title="Theirs", board=other_board, created_by=other_lead)
        self.auth(self.lead)
        self.assertEqual(self.client.get(self.URL).json()["pending_tasks"]["sources"]["flobrain"], 0)


class InternDashboardTests(Base):
    URL = "/api/me/intern-dashboard/"

    def test_requires_auth(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)

    def test_empty_dashboard_has_defaults(self):
        self.auth(make_user("newbie"))
        data = self.client.get(self.URL).json()
        self.assertEqual(data["hours"]["target"], 500)
        self.assertEqual(data["hours"]["completed"], 0)
        self.assertEqual(data["my_tasks"], [])
        self.assertIsNone(data["my_time"]["running"])

    # Mirror off: masterclasses_assigned falls back to NotionTeam.masterclass_count.
    @override_settings(NOTION_MASTERCLASSES_DATA_SOURCE_ID="")
    def test_full_dashboard(self):
        UserProfile.objects.create(user=self.intern, internship_target_hours=100)
        now = timezone.now()
        TimeEntry.objects.create(user=self.intern, start_time=now - timedelta(hours=3),
                                 end_time=now - timedelta(hours=1), duration=7200, status="completed")
        TimeEntry.objects.create(user=self.intern, start_time=now - timedelta(minutes=5), status="running")
        NotionMember.objects.create(notion_id="00000000-0000-0000-0000-0000000000a2",
                                    email="intern@example.test", user=self.intern,
                                    total_seconds=3600 * 8, status="Active")

        Task.objects.create(title="Due soon", board=self.board, created_by=self.lead,
                            assigned_to=self.intern, status=Task.STATUS_IN_PROGRESS,
                            due_date=self.today + timedelta(days=1))
        multi = Task.objects.create(title="Shared", board=self.board, created_by=self.lead,
                                    status=Task.STATUS_BLOCKED)
        multi.assignees.add(self.intern)
        Task.objects.create(title="Done", board=self.board, created_by=self.lead,
                            assigned_to=self.intern, status=Task.STATUS_DONE)
        Task.objects.create(title="Not mine", board=self.board, created_by=self.lead, assigned_to=self.member)
        self.notion_task("00000000-0000-0000-0000-000000000011", "In Progress",
                         email="intern@example.test", due_end=self.today + timedelta(days=3))
        Project.objects.create(name="Launch", team=self.team, created_by=self.lead,
                               target_date=self.today + timedelta(days=5))
        Todo.objects.create(title="Read guide", owner=self.intern)

        self.auth(self.intern)
        data = self.client.get(self.URL).json()
        self.assertEqual(data["hours"]["target"], 100)
        self.assertEqual(data["hours"]["sources"], {"flobrain": 2.0, "notion": 8.0})
        self.assertEqual(data["hours"]["completed"], 10.0)
        self.assertEqual(data["hours"]["percent"], 10.0)
        self.assertEqual(data["masterclasses_assigned"], 4)
        self.assertEqual(data["tasks_in_progress"]["sources"], {"flobrain": 1, "notion": 1})
        titles = [t["title"] for t in data["my_tasks"]]
        self.assertEqual(set(titles), {"Due soon", "Shared", "N 11"})
        self.assertEqual(titles[0], "Due soon")  # earliest due first
        self.assertEqual([b["title"] for b in data["blockers"]], ["Shared"])
        self.assertEqual({d["title"] for d in data["deadlines"]}, {"Due soon", "N 11", "Launch"})
        self.assertEqual(data["teams"][0]["lead"], "lead")
        self.assertEqual(data["todos"][0]["title"], "Read guide")
        self.assertIsNotNone(data["my_time"]["running"])
        self.assertEqual(data["learning"]["onboarding_status"], "Active")

    def test_does_not_leak_other_users_tasks(self):
        Task.objects.create(title="Member task", board=self.board, created_by=self.lead,
                            assigned_to=self.member)
        self.notion_task("00000000-0000-0000-0000-000000000012", "In Progress", email="member@example.test")
        self.auth(self.intern)
        self.assertEqual(self.client.get(self.URL).json()["my_tasks"], [])


class InternDashboardLearningTests(Base):
    """learning.* and masterclasses_assigned come from real masterclass data
    and match /api/masterclasses/assigned-to-me/."""

    URL = "/api/me/intern-dashboard/"

    def masterclass(self, nid, name, *team_ids):
        masterclass = NotionMasterclass.objects.create(
            notion_id=nid, name=name, url="https://www.notion.so/x"
        )
        for team_id in team_ids:
            NotionMasterclassTeam.objects.create(
                masterclass=masterclass, team_notion_id=team_id
            )
        return masterclass

    def setUp(self):
        super().setUp()
        other_notion_team = "3b3b1576-9551-80ec-bf33-d12fa39040ee"
        # Linked to two of the intern's teams: still counts once.
        self.done = self.masterclass(
            "00000000-0000-0000-0000-00000000c001", "Done",
            NOTION_TEAM, other_notion_team,
        )
        # Team-linked, no assignment row: not started, 0%.
        self.untouched = self.masterclass(
            "00000000-0000-0000-0000-00000000c002", "Untouched", NOTION_TEAM
        )
        # Not team-linked, explicitly assigned.
        self.explicit = self.masterclass(
            "00000000-0000-0000-0000-00000000c003", "Explicit"
        )
        # Linked to someone else's team only: not the intern's.
        self.masterclass(
            "00000000-0000-0000-0000-00000000c004", "Other team",
            "4c4c1576-9551-80ec-bf33-d12fa39040ee",
        )
        # The second team link comes from Notion membership only.
        notion_me = NotionMember.objects.create(
            notion_id="00000000-0000-0000-0000-0000000000b1",
            email="intern@example.test",
            user=self.intern,
        )
        NotionMemberTeam.objects.create(member=notion_me, team_notion_id=other_notion_team)

        MasterclassAssignment.objects.create(
            user=self.intern, masterclass=self.done,
            status="completed", progress=100, completed_at=timezone.now(),
        )
        MasterclassAssignment.objects.create(
            user=self.intern, masterclass=self.explicit,
            status="in_progress", progress=50, assigned_by=self.lead,
        )
        # Another user's progress must not affect the intern's numbers.
        MasterclassAssignment.objects.create(
            user=self.member, masterclass=self.untouched,
            status="completed", progress=100,
        )

    def test_learning_uses_real_deduplicated_numbers(self):
        self.auth(self.intern)
        data = self.client.get(self.URL).json()

        # NotionTeam.masterclass_count=4 (legacy) is ignored once mirrored.
        self.assertEqual(data["masterclasses_assigned"], 3)
        learning = data["learning"]
        self.assertEqual(learning["masterclasses_assigned"], 3)
        self.assertEqual(learning["masterclasses_completed"], 1)
        self.assertEqual(learning["masterclasses_in_progress"], 1)
        self.assertEqual(learning["masterclasses_not_started"], 1)
        self.assertEqual(learning["masterclasses_progress"], 50)  # (100+50+0)/3

        mine = self.client.get("/api/masterclasses/assigned-to-me/").json()
        self.assertEqual(mine["count"], learning["masterclasses_assigned"])
        self.assertEqual(
            [r["masterclass"]["name"] for r in mine["results"]],
            ["Done", "Explicit", "Untouched"],
        )

    def test_progress_update_is_reflected_on_dashboard(self):
        self.auth(self.intern)
        response = self.client.patch(
            f"/api/masterclasses/{self.untouched.notion_id}/progress/",
            {"status": "completed", "progress": 100},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        learning = self.client.get(self.URL).json()["learning"]
        self.assertEqual(learning["masterclasses_completed"], 2)
        self.assertEqual(learning["masterclasses_not_started"], 0)
        self.assertEqual(learning["masterclasses_progress"], 83)  # 250/3

    def test_archived_masterclasses_are_not_counted(self):
        NotionMasterclass.objects.filter(pk=self.done.pk).update(archived=True)
        self.auth(self.intern)
        learning = self.client.get(self.URL).json()["learning"]
        self.assertEqual(learning["masterclasses_assigned"], 2)
        self.assertEqual(learning["masterclasses_completed"], 0)
        # The progress row itself is kept.
        self.assertTrue(MasterclassAssignment.objects.filter(masterclass=self.done).exists())

    def test_no_assignments_means_zero_progress(self):
        self.auth(make_user("newbie"))
        learning = self.client.get(self.URL).json()["learning"]
        self.assertEqual(
            {k: v for k, v in learning.items() if k != "onboarding_status"},
            {
                "masterclasses_tracked": True,
                "masterclasses_assigned": 0,
                "masterclasses_not_started": 0,
                "masterclasses_completed": 0,
                "masterclasses_in_progress": 0,
                "masterclasses_progress": 0,
            },
        )


@override_settings(NOTION_MASTERCLASSES_DATA_SOURCE_ID="")
class InternDashboardLegacyLearningTests(Base):
    """Before the Masterclasses mirror exists, the count falls back to the
    Teams database's MasterClasses relation size (no progress known)."""

    def test_falls_back_to_team_masterclass_count(self):
        self.auth(self.intern)
        data = self.client.get("/api/me/intern-dashboard/").json()
        self.assertEqual(data["masterclasses_assigned"], 4)
        self.assertEqual(data["learning"]["masterclasses_progress"], 0)

    def test_fallback_breakdown_is_consistent_and_flagged_untracked(self):
        """Without a mirror nothing can have been started: the breakdown must
        add up to the assigned count, and the UI is told progress is not
        tracked (so it doesn't link to an empty /masterclass)."""
        self.auth(self.intern)
        learning = self.client.get("/api/me/intern-dashboard/").json()["learning"]
        self.assertFalse(learning["masterclasses_tracked"])
        self.assertEqual(learning["masterclasses_assigned"], 4)
        self.assertEqual(learning["masterclasses_not_started"], 4)
        self.assertEqual(learning["masterclasses_completed"], 0)
        self.assertEqual(learning["masterclasses_in_progress"], 0)
