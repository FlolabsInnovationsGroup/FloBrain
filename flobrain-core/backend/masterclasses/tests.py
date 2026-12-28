import uuid
from unittest import mock

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, QuerySet
from django.utils import timezone
from django.test import TestCase
from rest_framework.test import APIClient

from activity.models import ActivityLog
from masterclasses.models import MasterclassAssignment
from notion_sync.models import (
    NotionMasterclass,
    NotionMasterclassTeam,
    NotionMember,
    NotionMemberTeam,
)
from teams.models import Team, TeamMember
from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole


def make_user(name):
    return User.objects.create(
        username=name,
        email=f"{name}@example.test",
        password_hash="test-password",
        email_verified_at=timezone.now(),
    )


class MasterclassTestBase(TestCase):
    """Shared fixtures: one team (lead, intern, member) linked in Notion to
    AI Fundamentals; Advanced Robotics is linked to no team."""

    def setUp(self):
        self.client = APIClient()

        self.lead = make_user("lead")
        self.intern = make_user("intern")
        self.member = make_user("member")
        self.stranger = make_user("stranger")
        self.admin = make_user("admin")

        admin_role, _ = Role.objects.get_or_create(name="admin")
        UserRole.objects.create(user=self.admin, role=admin_role)

        self.team = Team.objects.create(
            name="AI Team",
            created_by=self.lead,
            notion_team_id=str(uuid.uuid4()),
        )

        TeamMember.objects.create(
            team=self.team,
            user=self.lead,
            role="lead",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.intern,
            role="intern",
        )
        TeamMember.objects.create(
            team=self.team,
            user=self.member,
            role="member",
        )

        self.other_team = Team.objects.create(
            name="Other Team",
            created_by=self.stranger,
            notion_team_id=str(uuid.uuid4()),
        )

        TeamMember.objects.create(
            team=self.other_team,
            user=self.stranger,
            role="lead",
        )

        self.masterclass = NotionMasterclass.objects.create(
            notion_id=str(uuid.uuid4()),
            name="AI Fundamentals",
            url="https://www.notion.so/ai-fundamentals",
        )

        NotionMasterclassTeam.objects.create(
            masterclass=self.masterclass,
            team_notion_id=self.team.notion_team_id,
        )

        self.other_masterclass = NotionMasterclass.objects.create(
            notion_id=str(uuid.uuid4()),
            name="Advanced Robotics",
            url="https://www.notion.so/robotics",
        )

    def auth(self, user):
        token = make_access_token(str(user.id))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

    # ---- helpers -------------------------------------------------------

    def url(self, masterclass=None, suffix=""):
        masterclass = masterclass or self.masterclass
        return f"/api/masterclasses/{masterclass.notion_id}/{suffix}"

    def make_xss_masterclass(self):
        """A masterclass whose stored name/url contain markup, as if written
        by admin or a buggy import (the sync itself cleans names)."""
        masterclass = NotionMasterclass.objects.create(
            notion_id=str(uuid.uuid4()),
            name='<script>alert(1)</script>Safe <b>Name</b>',
            url="javascript:alert(1)",
        )
        NotionMasterclassTeam.objects.create(
            masterclass=masterclass,
            team_notion_id=self.team.notion_team_id,
        )
        return masterclass


class MasterclassAPITests(MasterclassTestBase):
    def test_masterclass_list_requires_authentication(self):
        response = self.client.get("/api/masterclasses/")
        self.assertEqual(response.status_code, 401)

    def test_masterclass_detail_requires_authentication(self):
        response = self.client.get(
            f"/api/masterclasses/{self.masterclass.notion_id}/"
        )
        self.assertEqual(response.status_code, 401)

    def test_intern_sees_masterclasses_linked_to_own_team(self):
        self.auth(self.intern)

        response = self.client.get("/api/masterclasses/")

        self.assertEqual(response.status_code, 200, response.content)
        names = {
            item["name"]
            for item in response.json()["results"]
        }

        self.assertIn("AI Fundamentals", names)
        self.assertNotIn("Advanced Robotics", names)

    def test_inaccessible_masterclass_returns_404(self):
        self.auth(self.intern)

        response = self.client.get(
            f"/api/masterclasses/{self.other_masterclass.notion_id}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_masterclass_search(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/",
            {"search": "Fundamentals"},
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            len(response.json()["results"]),
            1,
        )

    def test_invalid_page_returns_400(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/",
            {"page": "invalid"},
        )

        self.assertEqual(response.status_code, 400)

    def test_assigned_to_me_requires_authentication(self):
        response = self.client.get(
            "/api/masterclasses/assigned-to-me/"
        )

        self.assertEqual(response.status_code, 401)

    def test_team_linked_masterclass_appears_in_assigned_to_me(self):
        self.auth(self.intern)

        response = self.client.get(
            "/api/masterclasses/assigned-to-me/"
        )

        self.assertEqual(response.status_code, 200, response.content)

        names = {
            item["masterclass"]["name"]
            for item in response.json()["results"]
        }

        self.assertIn("AI Fundamentals", names)

    def test_lead_can_assign_masterclass_to_team_intern(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.intern.id)],
                "due_date": "2027-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)

        assignment = MasterclassAssignment.objects.get(
            user=self.intern,
            masterclass=self.masterclass,
        )

        self.assertEqual(assignment.assigned_by, self.lead)
        self.assertEqual(assignment.status, "not_started")
        self.assertEqual(assignment.progress, 0)

    def test_member_cannot_assign_masterclass(self):
        self.auth(self.member)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.intern.id)],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_lead_cannot_assign_to_user_outside_their_team(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": [str(self.stranger.id)],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_assignment_user_id_returns_400(self):
        self.auth(self.lead)

        response = self.client.post(
            f"/api/masterclasses/{self.masterclass.notion_id}/assign/",
            {
                "user_ids": ["invalid-uuid"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        # Field errors at the top level, not wrapped in "detail".
        self.assertIn("user_ids", response.json())
        self.assertNotIn("detail", response.json())

    def test_intern_can_update_own_progress(self):
        assignment = MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in_progress",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "in_progress")

        assignment.refresh_from_db()
        self.assertEqual(assignment.status, "in_progress")
        self.assertEqual(assignment.progress, 50)

    def test_completion_sets_completed_at(self):
        assignment = MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "completed",
                "progress": 100,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.content)

        assignment.refresh_from_db()
        self.assertEqual(assignment.status, "completed")
        self.assertEqual(assignment.progress, 100)
        self.assertIsNotNone(assignment.completed_at)

    def test_completed_status_requires_100_percent(self):
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
        )

        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "completed",
                "progress": 80,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_progress_above_100_returns_400(self):
        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in_progress",
                "progress": 120,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("progress", response.json())
        self.assertNotIn("detail", response.json())

    def test_invalid_progress_status_returns_400(self):
        self.auth(self.intern)

        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "unknown",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_progress_endpoint_requires_authentication(self):
        response = self.client.patch(
            f"/api/masterclasses/{self.masterclass.notion_id}/progress/",
            {
                "status": "in progress",
                "progress": 50,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)


class MasterclassReadTests(MasterclassTestBase):
    def test_detail_returns_notion_link(self):
        self.auth(self.intern)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            response.json(),
            {
                "notion_id": self.masterclass.notion_id,
                "name": "AI Fundamentals",
                "url": "https://www.notion.so/ai-fundamentals",
            },
        )

    def test_unknown_masterclass_returns_404(self):
        self.auth(self.intern)
        response = self.client.get(f"/api/masterclasses/{uuid.uuid4()}/")
        self.assertEqual(response.status_code, 404)

    def test_list_pagination_shape(self):
        self.auth(self.intern)
        response = self.client.get("/api/masterclasses/", {"page_size": 1})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["pagination"]["count"], 1)
        self.assertEqual(body["pagination"]["page"], 1)
        self.assertEqual(
            set(body["results"][0]), {"notion_id", "name", "url"}
        )

    def test_list_invalid_page_size_returns_400(self):
        self.auth(self.intern)
        response = self.client.get("/api/masterclasses/", {"page_size": "x"})
        self.assertEqual(response.status_code, 400)

    def test_admin_sees_every_masterclass(self):
        self.auth(self.admin)
        names = {
            m["name"]
            for m in self.client.get("/api/masterclasses/").json()["results"]
        }
        self.assertEqual(names, {"AI Fundamentals", "Advanced Robotics"})

    def test_lead_browses_full_catalogue_but_member_does_not(self):
        """Leads need the whole catalogue to pick what to assign; plain
        members still only see their team's masterclasses."""
        self.auth(self.lead)
        names = {
            m["name"]
            for m in self.client.get("/api/masterclasses/").json()["results"]
        }
        self.assertEqual(names, {"AI Fundamentals", "Advanced Robotics"})
        self.assertEqual(
            self.client.get(self.url(self.other_masterclass)).status_code, 200
        )

        self.auth(self.member)
        self.assertEqual(
            self.client.get(self.url(self.other_masterclass)).status_code, 404
        )

    def test_personal_email_match_does_not_grant_access(self):
        """Registration doesn't verify email, so matching a Notion member by
        personal_email (or the NotionMember.user link derived from it) must
        not hand out that member's team masterclasses."""
        notion_team = str(uuid.uuid4())
        member = NotionMember.objects.create(
            notion_id=str(uuid.uuid4()),
            email="alice@company.test",
            personal_email="impostor@example.test",
        )
        NotionMemberTeam.objects.create(member=member, team_notion_id=notion_team)
        NotionMasterclassTeam.objects.create(
            masterclass=self.other_masterclass, team_notion_id=notion_team
        )
        impostor = make_user("impostor")
        # As link_members_to_users would do for a personal_email match.
        NotionMember.objects.filter(pk=member.pk).update(user=impostor)

        self.auth(impostor)
        self.assertEqual(
            self.client.get(self.url(self.other_masterclass)).status_code, 404
        )
        self.assertEqual(self.client.get("/api/masterclasses/").json()["results"], [])
        self.assertEqual(
            self.client.get("/api/masterclasses/assigned-to-me/").json()["count"], 0
        )
        response = self.client.patch(
            self.url(self.other_masterclass, "progress/"),
            {"status": "completed", "progress": 100},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(MasterclassAssignment.objects.exists())
        self.assertFalse(
            ActivityLog.objects.filter(
                activity_type=ActivityLog.TYPE_MASTERCLASS_COMPLETED
            ).exists()
        )

    def test_explicitly_assigned_masterclass_is_visible(self):
        MasterclassAssignment.objects.create(
            user=self.intern, masterclass=self.other_masterclass
        )
        self.auth(self.intern)
        self.assertEqual(
            self.client.get(self.url(self.other_masterclass)).status_code, 200
        )

    def test_archived_masterclass_is_hidden(self):
        NotionMasterclass.objects.filter(pk=self.masterclass.pk).update(
            archived=True
        )
        self.auth(self.intern)
        self.assertEqual(
            self.client.get("/api/masterclasses/").json()["results"], []
        )
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(
            self.client.get("/api/masterclasses/assigned-to-me/").json()[
                "count"
            ],
            0,
        )

    def test_list_and_detail_strip_html_and_unsafe_urls(self):
        xss = self.make_xss_masterclass()
        self.auth(self.intern)

        listing = self.client.get("/api/masterclasses/")
        self.assertNotIn(b"<script", listing.content)
        self.assertNotIn(b"javascript:", listing.content)
        item = next(
            r for r in listing.json()["results"]
            if r["notion_id"] == xss.notion_id
        )
        self.assertEqual(item["name"], "Safe Name")
        self.assertEqual(item["url"], "")

        detail = self.client.get(self.url(xss))
        self.assertEqual(detail.status_code, 200)
        self.assertNotIn(b"<script", detail.content)
        self.assertEqual(detail.json()["name"], "Safe Name")

    def test_search_with_markup_is_harmless(self):
        self.auth(self.intern)
        response = self.client.get(
            "/api/masterclasses/", {"search": "<script>alert(1)</script>"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])


class AssignedToMeTests(MasterclassTestBase):
    URL = "/api/masterclasses/assigned-to-me/"

    def test_merges_explicit_and_team_links_without_leaking(self):
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            assigned_by=self.lead,
            status=MasterclassAssignment.STATUS_IN_PROGRESS,
            progress=40,
            due_date="2027-02-01",
        )
        # Another user's assignment must not show up for the intern.
        MasterclassAssignment.objects.create(
            user=self.member, masterclass=self.other_masterclass
        )

        self.auth(self.intern)
        body = self.client.get(self.URL).json()

        self.assertEqual(body["count"], 1)
        item = body["results"][0]
        self.assertEqual(item["masterclass"]["name"], "AI Fundamentals")
        self.assertEqual(item["status"], "in_progress")
        self.assertEqual(item["progress"], 40)
        self.assertEqual(item["due_date"], "2027-02-01")
        self.assertEqual(item["assigned_by_name"], "lead")
        self.assertEqual(item["assignment_source"], "explicit")
        self.assertIsNotNone(item["id"])

    def test_team_linked_row_has_defaults(self):
        self.auth(self.intern)
        item = self.client.get(self.URL).json()["results"][0]
        self.assertEqual(
            item,
            {
                "id": None,
                "masterclass": {
                    "notion_id": self.masterclass.notion_id,
                    "name": "AI Fundamentals",
                    "url": "https://www.notion.so/ai-fundamentals",
                },
                "assigned_by_name": None,
                "due_date": None,
                "status": "not_started",
                "progress": 0,
                "completed_at": None,
                "assignment_source": "notion_team",
            },
        )

    def test_notion_member_team_link_counts_without_flobrain_team(self):
        """Team membership known only in Notion (matched by email) still
        makes the team's masterclasses assigned, visible and updatable."""
        loner = make_user("loner")
        notion_team = str(uuid.uuid4())
        member = NotionMember.objects.create(
            notion_id=str(uuid.uuid4()), email="loner@example.test"
        )
        NotionMemberTeam.objects.create(member=member, team_notion_id=notion_team)
        NotionMasterclassTeam.objects.create(
            masterclass=self.other_masterclass, team_notion_id=notion_team
        )

        self.auth(loner)
        body = self.client.get(self.URL).json()
        self.assertEqual(
            [r["masterclass"]["name"] for r in body["results"]],
            ["Advanced Robotics"],
        )
        self.assertEqual(
            self.client.get(self.url(self.other_masterclass)).status_code, 200
        )
        response = self.client.patch(
            self.url(self.other_masterclass, "progress/"),
            {"status": "in_progress", "progress": 10},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_strips_html(self):
        self.make_xss_masterclass()
        self.auth(self.intern)
        response = self.client.get(self.URL)
        self.assertNotIn(b"<script", response.content)
        self.assertIn(
            "Safe Name",
            [r["masterclass"]["name"] for r in response.json()["results"]],
        )

    def test_stranger_sees_nothing(self):
        self.auth(self.stranger)
        self.assertEqual(self.client.get(self.URL).json(), {"count": 0, "results": []})


class AssignTests(MasterclassTestBase):
    def test_assign_requires_authentication(self):
        response = self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(MasterclassAssignment.objects.exists())

    def test_intern_cannot_assign(self):
        self.auth(self.intern)
        response = self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(self.member.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_lead_can_assign_catalogue_masterclass_not_linked_to_team(self):
        """Which masterclass is not restricted; who it goes to is."""
        self.auth(self.lead)
        response = self.client.post(
            self.url(self.other_masterclass, "assign/"),
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(
            MasterclassAssignment.objects.filter(
                user=self.intern, masterclass=self.other_masterclass
            ).exists()
        )

    def test_lead_cannot_assign_catalogue_masterclass_to_other_team(self):
        self.auth(self.lead)
        response = self.client.post(
            self.url(self.other_masterclass, "assign/"),
            {"user_ids": [str(self.stranger.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(MasterclassAssignment.objects.exists())

    def test_archived_masterclass_cannot_be_assigned(self):
        NotionMasterclass.objects.filter(pk=self.masterclass.pk).update(
            archived=True
        )
        self.auth(self.lead)
        response = self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_assign_unknown_masterclass_returns_404(self):
        self.auth(self.lead)
        response = self.client.post(
            f"/api/masterclasses/{uuid.uuid4()}/assign/",
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_lead_of_team_without_notion_link_can_assign(self):
        """Being a lead is a FloBrain role; a team without notion_team_id
        (common: it is only settable in Django admin) must still let its lead
        assign catalogue masterclasses to the team's members."""
        plain_lead = make_user("plainlead")
        plain_intern = make_user("plainintern")
        team = Team.objects.create(name="Plain", created_by=plain_lead)
        TeamMember.objects.create(team=team, user=plain_lead, role="lead")
        TeamMember.objects.create(team=team, user=plain_intern, role="intern")

        self.auth(plain_lead)
        response = self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(plain_intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(
            MasterclassAssignment.objects.filter(user=plain_intern).exists()
        )
        # The assignment makes it visible to the intern even with no team link.
        self.auth(plain_intern)
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_bad_bodies_return_400(self):
        self.auth(self.lead)
        bodies = [
            {},
            {"user_ids": []},
            {"user_ids": "not-a-list"},
            {"user_ids": ["<script>alert(1)</script>"]},
            {"user_ids": [str(self.intern.id)], "due_date": "not-a-date"},
            {"user_ids": [str(self.intern.id)], "due_date": "<script>"},
            {"user_ids": [str(uuid.uuid4())] * 101},
        ]
        for body in bodies:
            with self.subTest(body=body):
                response = self.client.post(
                    self.url(suffix="assign/"), body, format="json"
                )
                self.assertEqual(response.status_code, 400, response.content)
                self.assertNotIn(b"<script", response.content)
        self.assertFalse(MasterclassAssignment.objects.exists())

    def test_lead_assigns_multiple_users_and_records_activity(self):
        self.auth(self.lead)
        response = self.client.post(
            self.url(suffix="assign/"),
            {
                "user_ids": [str(self.intern.id), str(self.member.id)],
                "due_date": "2027-03-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body["created"], body["updated"]), (2, 0))
        self.assertEqual(len(body["assignments"]), 2)
        self.assertNotIn(b"<script", response.content)

        logs = ActivityLog.objects.filter(
            activity_type=ActivityLog.TYPE_MASTERCLASS_ASSIGNED, actor=self.lead
        )
        self.assertEqual(logs.count(), 2)
        self.assertEqual(set(logs.values_list("team", flat=True)), {self.team.id})
        assignment = MasterclassAssignment.objects.get(user=self.intern)
        self.assertTrue(logs.filter(target_id=str(assignment.pk)).exists())

    def test_reassign_updates_row_and_logs_only_changes(self):
        self.auth(self.lead)
        body = {"user_ids": [str(self.intern.id)], "due_date": "2027-03-01"}
        self.client.post(self.url(suffix="assign/"), body, format="json")
        again = self.client.post(self.url(suffix="assign/"), body, format="json")

        self.assertEqual((again.json()["created"], again.json()["updated"]), (0, 1))
        self.assertEqual(MasterclassAssignment.objects.count(), 1)
        assigned = ActivityLog.objects.filter(
            activity_type=ActivityLog.TYPE_MASTERCLASS_ASSIGNED
        )
        self.assertEqual(assigned.count(), 1)

        body["due_date"] = "2027-04-01"
        self.client.post(self.url(suffix="assign/"), body, format="json")
        self.assertEqual(assigned.count(), 2)
        self.assertEqual(
            str(MasterclassAssignment.objects.get().due_date), "2027-04-01"
        )

    def test_reassign_keeps_existing_progress(self):
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            status=MasterclassAssignment.STATUS_IN_PROGRESS,
            progress=30,
        )
        self.auth(self.lead)
        self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        assignment = MasterclassAssignment.objects.get()
        self.assertEqual((assignment.progress, assignment.assigned_by), (30, self.lead))

    def test_reassign_without_due_date_keeps_it_and_null_clears_it(self):
        self.auth(self.lead)
        target = {"user_ids": [str(self.intern.id)]}
        self.client.post(self.url(suffix="assign/"), {**target, "due_date": "2027-05-01"}, format="json")
        self.client.post(self.url(suffix="assign/"), target, format="json")
        self.assertEqual(str(MasterclassAssignment.objects.get().due_date), "2027-05-01")
        self.client.post(self.url(suffix="assign/"), {**target, "due_date": None}, format="json")
        self.assertIsNone(MasterclassAssignment.objects.get().due_date)

    def test_admin_can_assign_any_masterclass_to_anyone(self):
        teamless = make_user("teamless")
        self.auth(self.admin)
        response = self.client.post(
            self.url(self.other_masterclass, "assign/"),
            {"user_ids": [str(self.stranger.id), str(teamless.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(MasterclassAssignment.objects.count(), 2)

    def test_admin_assigning_unknown_user_returns_404(self):
        self.auth(self.admin)
        response = self.client.post(
            self.url(suffix="assign/"),
            {"user_ids": [str(uuid.uuid4())]},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_concurrent_insert_does_not_fail_the_batch(self):
        """Simulates the race: the intern's row is inserted by someone else
        after the assign view looked and found nothing. The unique
        constraint fires, get_or_create re-reads the row, and the rest of the
        batch is still saved (no 500, no rollback)."""
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            status=MasterclassAssignment.STATUS_IN_PROGRESS,
            progress=40,
        )
        real_get = QuerySet.get
        missed = []

        def get_missing_first_lookup(qs, *args, **kwargs):
            # The first lookup of the existing row "misses", as if the other
            # insert had not committed yet when we looked.
            if qs.model is MasterclassAssignment and not missed:
                missed.append(True)
                raise MasterclassAssignment.DoesNotExist
            return real_get(qs, *args, **kwargs)

        self.auth(self.lead)
        with mock.patch.object(QuerySet, "get", get_missing_first_lookup):
            response = self.client.post(
                self.url(suffix="assign/"),
                {"user_ids": [str(self.intern.id), str(self.member.id)]},
                format="json",
            )

        self.assertTrue(missed)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            (response.json()["created"], response.json()["updated"]), (1, 1)
        )
        self.assertEqual(MasterclassAssignment.objects.count(), 2)
        kept = MasterclassAssignment.objects.get(user=self.intern)
        self.assertEqual((kept.progress, kept.assigned_by), (40, self.lead))

    def test_activity_details_are_stripped_of_html(self):
        """The activity feed returns details verbatim, so the stored name's
        markup must not reach it on assign or on completion."""
        masterclass = self.make_xss_masterclass()

        self.auth(self.admin)
        response = self.client.post(
            self.url(masterclass, "assign/"),
            {"user_ids": [str(self.intern.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

        self.auth(self.intern)
        response = self.client.patch(
            self.url(masterclass, "progress/"),
            {"status": "completed", "progress": 100},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

        for activity_type, prefix in (
            (ActivityLog.TYPE_MASTERCLASS_ASSIGNED, "Assigned masterclass"),
            (ActivityLog.TYPE_MASTERCLASS_COMPLETED, "Completed masterclass"),
        ):
            with self.subTest(activity_type=activity_type):
                details = ActivityLog.objects.get(
                    activity_type=activity_type
                ).details
                self.assertNotIn("<script", details)
                self.assertNotIn("<b>", details)
                self.assertEqual(details, f"{prefix}: Safe Name")


class ProgressTests(MasterclassTestBase):
    def patch(self, body, masterclass=None):
        return self.client.patch(
            self.url(masterclass, "progress/"), body, format="json"
        )

    def test_progress_on_inaccessible_masterclass_returns_404(self):
        self.auth(self.intern)
        response = self.patch(
            {"status": "in_progress", "progress": 10}, self.other_masterclass
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(MasterclassAssignment.objects.exists())

    def test_progress_on_unknown_masterclass_returns_404(self):
        self.auth(self.intern)
        response = self.client.patch(
            f"/api/masterclasses/{uuid.uuid4()}/progress/",
            {"status": "in_progress", "progress": 10},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_first_update_creates_row_for_team_linked_masterclass(self):
        self.auth(self.intern)
        response = self.patch({"status": "in_progress", "progress": 25})
        self.assertEqual(response.status_code, 200, response.content)
        assignment = MasterclassAssignment.objects.get(user=self.intern)
        self.assertEqual((assignment.status, assignment.progress), ("in_progress", 25))
        self.assertIsNone(assignment.assigned_by)

    def test_only_own_assignment_changes(self):
        theirs = MasterclassAssignment.objects.create(
            user=self.intern, masterclass=self.masterclass
        )
        self.auth(self.member)
        self.assertEqual(
            self.patch({"status": "in_progress", "progress": 70}).status_code, 200
        )
        theirs.refresh_from_db()
        self.assertEqual((theirs.status, theirs.progress), ("not_started", 0))
        mine = MasterclassAssignment.objects.get(user=self.member)
        self.assertEqual(mine.progress, 70)

    def test_legacy_spaced_status_is_accepted_and_normalised(self):
        self.auth(self.intern)
        response = self.patch({"status": "in progress", "progress": 20})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "in_progress")

    def test_completed_logged_once_and_completed_at_kept(self):
        self.auth(self.intern)
        first = self.patch({"status": "completed", "progress": 100}).json()
        second = self.patch({"status": "completed", "progress": 100}).json()

        self.assertIsNotNone(first["completed_at"])
        self.assertEqual(first["completed_at"], second["completed_at"])
        logs = ActivityLog.objects.filter(
            activity_type=ActivityLog.TYPE_MASTERCLASS_COMPLETED, actor=self.intern
        )
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs.get().team, self.team)

    def test_reopening_clears_completed_at(self):
        self.auth(self.intern)
        self.patch({"status": "completed", "progress": 100})
        response = self.patch({"status": "in_progress", "progress": 90})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(response.json()["completed_at"])
        self.assertIsNone(MasterclassAssignment.objects.get().completed_at)

    def test_bad_bodies_return_400_without_changes(self):
        MasterclassAssignment.objects.create(
            user=self.intern,
            masterclass=self.masterclass,
            status=MasterclassAssignment.STATUS_IN_PROGRESS,
            progress=40,
        )
        self.auth(self.intern)
        bodies = [
            {},
            {"status": "in_progress"},
            {"progress": 50},
            {"status": "in_progress", "progress": -1},
            {"status": "in_progress", "progress": "abc"},
            {"status": "in_progress", "progress": 100},
            {"status": "not_started", "progress": 60},
            {"status": "<script>alert(1)</script>", "progress": 50},
            {"status": "in_progress", "progress": "<script>"},
        ]
        for body in bodies:
            with self.subTest(body=body):
                response = self.patch(body)
                self.assertEqual(response.status_code, 400, response.content)
                self.assertNotIn(b"<script", response.content)
        assignment = MasterclassAssignment.objects.get()
        self.assertEqual((assignment.status, assignment.progress), ("in_progress", 40))

    def test_response_strips_html(self):
        xss = self.make_xss_masterclass()
        self.auth(self.intern)
        response = self.patch({"status": "in_progress", "progress": 5}, xss)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn(b"<script", response.content)
        self.assertEqual(response.json()["masterclass"]["name"], "Safe Name")
        self.assertEqual(response.json()["masterclass"]["url"], "")


class ConstraintTests(MasterclassTestBase):
    def test_db_rejects_duplicate_assignment(self):
        MasterclassAssignment.objects.create(user=self.intern, masterclass=self.masterclass)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MasterclassAssignment.objects.create(user=self.intern, masterclass=self.masterclass)

    def test_db_rejects_progress_above_100(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            MasterclassAssignment.objects.create(
                user=self.intern, masterclass=self.masterclass, progress=101
            )

    def test_db_rejects_negative_progress(self):
        # PositiveSmallIntegerField has its own >= 0 check on some backends;
        # either constraint failing is an IntegrityError.
        with self.assertRaises(IntegrityError), transaction.atomic():
            MasterclassAssignment.objects.create(
                user=self.intern, masterclass=self.masterclass, progress=-1
            )

    def test_masterclass_with_progress_cannot_be_deleted(self):
        MasterclassAssignment.objects.create(user=self.intern, masterclass=self.masterclass)
        with self.assertRaises(ProtectedError):
            self.masterclass.delete()


class StatusValueTests(TestCase):
    def test_legacy_aliases_map_to_spec_values(self):
        self.assertEqual(
            MasterclassAssignment.LEGACY_STATUS_ALIASES,
            {"not started": "not_started", "in progress": "in_progress"},
        )
        self.assertEqual(
            [c for c, _ in MasterclassAssignment.STATUS_CHOICES],
            ["not_started", "in_progress", "completed"],
        )
