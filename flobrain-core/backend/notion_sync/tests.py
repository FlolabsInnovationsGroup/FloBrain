"""Notion mirror: parsing, HTTP client behaviour, sync, user linking, admin API."""
from datetime import datetime, timezone as dt_timezone
from unittest import mock

from django.core.cache import cache
from django.utils import timezone
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from users.jwt_utils import make_access_token
from users.models import Role, User, UserRole

from . import parsing
from .client import NotionClient, NotionError
from .models import (
    NotionMasterclass,
    NotionMasterclassTeam,
    NotionMember,
    NotionSyncState,
    NotionTask,
    NotionTaskPerson,
    NotionTeam,
)
from .services import tasks_for_teams, tasks_for_user
from .sync import SyncAlreadyRunning, run_sync

TEAM_ID = "2a2a1576-9551-80ec-bf33-d12fa39040ee"
MEMBER_ID = "336a1576-9551-81de-a0c4-f0eec403d7af"
TASK_ID = "42aa1576-9551-807b-ab4b-d72e9f4200bf"
TASK_ID_2 = "428a1576-9551-80a4-9717-d0d1c4146293"
MASTERCLASS_ID = "52aa1576-9551-80ab-bc4d-d72e9f4200bf"


def rich(text):
    return [{"plain_text": text}]


def team_page(page_id=TEAM_ID, name="Backend", edited="2026-12-01T10:00:00.000Z"):
    return {
        "object": "page", "id": page_id, "url": f"https://www.notion.so/{page_id.replace('-', '')}",
        "last_edited_time": edited,
        "properties": {
            "Full Name": {"type": "title", "title": rich(name)},
            "Status": {"type": "select", "select": {"name": "Active"}},
            "MasterClasses": {"type": "relation", "relation": [{"id": TASK_ID}, {"id": TASK_ID_2}]},
        },
    }


def member_page(email="Intern@Example.test"):
    return {
        "object": "page", "id": MEMBER_ID, "url": "https://www.notion.so/x",
        "last_edited_time": "2026-12-01T10:00:00.000Z",
        "properties": {
            "Name": {"type": "title", "title": rich("Ada <script>x</script>Intern")},
            "Email": {"type": "email", "email": email},
            "Role": {"type": "select", "select": {"name": "Intern"}},
            "Status": {"type": "status", "status": {"name": "Active"}},
            "Team": {"type": "relation", "relation": [{"id": TEAM_ID}]},
            "Total s": {"type": "rollup", "rollup": {"type": "number", "number": 7200}},
        },
    }


def task_page(page_id=TASK_ID, status="In Progress", edited="2026-12-02T10:00:00.000Z"):
    return {
        "object": "page", "id": page_id, "url": "javascript:alert(1)",
        "created_time": "2026-12-01T09:00:00.000Z", "last_edited_time": edited,
        "properties": {
            "Name": {"type": "title", "title": rich("Build endpoints")},
            "Status": {"type": "status", "status": {"name": status}},
            "Priority": {"type": "select", "select": {"name": "High"}},
            " Team": {"type": "relation", "relation": [{"id": TEAM_ID}]},
            "Team Members": {"type": "relation", "relation": [{"id": MEMBER_ID}]},
            "Assignees": {"type": "people", "people": [
                {"object": "user", "person": {"email": "Lead@Example.test"}},
            ]},
            "Calendar duration": {"type": "date", "date": {"start": "2026-12-01", "end": "2026-12-10"}},
            "Blocked by": {"type": "relation", "relation": []},
        },
    }

def masterclass_page(
    page_id=MASTERCLASS_ID,
    name="Python Masterclass",
    teams=(TEAM_ID,),
    relation_name="Teams",
    url=None,
    edited="2026-12-03T10:00:00.000Z",
):
    return {
        "object": "page",
        "id": page_id,
        "url": url if url is not None else f"https://www.notion.so/{page_id.replace('-', '')}",
        "last_edited_time": edited,
        "properties": {
            "Name": {"type": "title", "title": rich(name)},
            relation_name: {
                "type": "relation",
                "relation": [{"id": team_id} for team_id in teams],
            },
        },
    }


class FakeClient:
    def __init__(self, pages_by_source):
        self.pages = pages_by_source
        self.calls = []

    def query_data_source(self, data_source_id, *, edited_since=None):
        self.calls.append((data_source_id, edited_since))
        yield from self.pages.get(data_source_id, [])


@override_settings(
    NOTION_TEAMS_DATA_SOURCE_ID="teams-ds",
    NOTION_MEMBERS_DATA_SOURCE_ID="members-ds",
    NOTION_TASKS_DATA_SOURCE_ID="tasks-ds",
    NOTION_MASTERCLASSES_DATA_SOURCE_ID="masterclasses-ds",
)
class SyncTests(TestCase):
    def setUp(self):
        cache.clear()
        self.intern = User.objects.create(username="ada", email="intern@example.test", password_hash="x", email_verified_at=timezone.now())
        self.lead = User.objects.create(username="lead", email="lead@example.test", password_hash="x", email_verified_at=timezone.now())

    def client_with(self, tasks=None, members=None, teams=None, masterclasses=None):
        return FakeClient({
            "teams-ds": teams if teams is not None else [team_page()],
            "members-ds": members if members is not None else [member_page()],
            "tasks-ds": tasks if tasks is not None else [task_page()],
            "masterclasses-ds": (
                masterclasses if masterclasses is not None else []
            ),
        })

    def test_full_sync_mirrors_and_links_users(self):
        counts = run_sync(full=True, client=self.client_with())
        self.assertEqual(
            counts,
            {
                "teams": 1,
                "members": 1,
                "tasks": 1,
                "masterclasses": 0,
            },
        )

        team = NotionTeam.objects.get()
        self.assertEqual((team.name, team.masterclass_count), ("Backend", 2))
        member = NotionMember.objects.get()
        self.assertEqual(member.email, "intern@example.test")
        self.assertEqual(member.name, "Ada Intern")  # HTML stripped
        self.assertEqual(member.user, self.intern)
        self.assertEqual(member.total_seconds, 7200)

        task = NotionTask.objects.get()
        self.assertEqual(task.url, "")  # non-Notion URL dropped
        self.assertEqual(str(task.due_end), "2026-12-10")
        people = set(NotionTaskPerson.objects.values_list("email", "relation"))
        self.assertEqual(people, {("lead@example.test", "assignee"), ("intern@example.test", "member")})

        self.assertEqual(list(tasks_for_user(self.intern)), [task])
        self.assertEqual(list(tasks_for_user(self.lead)), [task])
        self.assertEqual(list(tasks_for_teams([TEAM_ID])), [task])

    def test_incremental_sync_uses_watermark_and_full_sync_prunes(self):
        run_sync(full=True, client=self.client_with(tasks=[task_page(), task_page(TASK_ID_2)]))
        self.assertEqual(NotionTask.objects.count(), 2)

        fake = self.client_with(tasks=[task_page(status="Done", edited="2026-12-03T10:00:00.000Z")])
        run_sync(client=fake)
        since = dict((ds, s) for ds, s in fake.calls)["tasks-ds"]
        self.assertIsNotNone(since)
        self.assertEqual(NotionTask.objects.get(notion_id=TASK_ID).status, "Done")
        self.assertEqual(NotionTask.objects.count(), 2)  # incremental never deletes

        run_sync(full=True, client=self.client_with(tasks=[task_page()]))
        self.assertEqual(NotionTask.objects.count(), 1)

    def test_masterclass_sync_mirrors_masterclass_and_team_links(self):
        counts = run_sync(
            full=True,
            client=self.client_with(
                masterclasses=[masterclass_page()],
            ),
        )

        self.assertEqual(counts["masterclasses"], 1)

        masterclass = NotionMasterclass.objects.get(
            notion_id=MASTERCLASS_ID,
        )

        self.assertEqual(masterclass.name, "Python Masterclass")
        self.assertTrue(masterclass.url.startswith("https://www.notion.so/"))

        self.assertTrue(
            NotionMasterclassTeam.objects.filter(
                masterclass=masterclass,
                team_notion_id=TEAM_ID,
            ).exists()
        )

    def masterclass_links(self, masterclass_id=MASTERCLASS_ID):
        return set(
            NotionMasterclassTeam.objects.filter(
                masterclass_id=masterclass_id
            ).values_list("team_notion_id", flat=True)
        )

    def assign(self, masterclass_id=MASTERCLASS_ID, **fields):
        from masterclasses.models import MasterclassAssignment

        return MasterclassAssignment.objects.create(
            user=self.intern, masterclass_id=masterclass_id, **fields
        )

    @override_settings(NOTION_MASTERCLASSES_DATA_SOURCE_ID="")
    def test_masterclass_skipped_when_unconfigured(self):
        fake = self.client_with(masterclasses=[masterclass_page()])
        counts = run_sync(full=True, client=fake)
        self.assertEqual(counts["masterclasses"], 0)
        self.assertFalse(NotionMasterclass.objects.exists())
        self.assertFalse(NotionSyncState.objects.filter(source="masterclasses").exists())
        self.assertNotIn("masterclasses-ds", [ds for ds, _ in fake.calls])

    def test_masterclass_resync_updates_name_and_replaces_team_links(self):
        other_team = "3b3b1576-9551-80ec-bf33-d12fa39040ee"
        run_sync(full=True, client=self.client_with(masterclasses=[masterclass_page()]))
        self.assertEqual(self.masterclass_links(), {TEAM_ID})

        run_sync(client=self.client_with(masterclasses=[masterclass_page(
            name="Python 2", teams=(other_team,), edited="2026-12-04T10:00:00.000Z",
        )]))
        self.assertEqual(NotionMasterclass.objects.get().name, "Python 2")
        self.assertEqual(self.masterclass_links(), {other_team})

        run_sync(client=self.client_with(masterclasses=[masterclass_page(
            teams=(), edited="2026-12-05T10:00:00.000Z",
        )]))
        self.assertEqual(self.masterclass_links(), set())

    def test_masterclass_accepts_team_relation_name(self):
        run_sync(full=True, client=self.client_with(
            masterclasses=[masterclass_page(relation_name="Team")]
        ))
        self.assertEqual(self.masterclass_links(), {TEAM_ID})

    def test_masterclass_name_html_stripped_and_bad_url_dropped(self):
        run_sync(full=True, client=self.client_with(masterclasses=[
            masterclass_page(
                name="<script>alert(1)</script>Safe <b>Name</b>",
                url="https://evil.example/x",
            ),
            masterclass_page(
                page_id="62aa1576-9551-80ab-bc4d-d72e9f4200bf",
                url="javascript:alert(1)",
            ),
        ]))
        first = NotionMasterclass.objects.get(notion_id=MASTERCLASS_ID)
        self.assertEqual(first.name, "Safe Name")
        self.assertEqual(first.url, "")
        self.assertEqual(
            NotionMasterclass.objects.get(notion_id="62aa1576-9551-80ab-bc4d-d72e9f4200bf").url, ""
        )

    def test_trashed_masterclass_is_archived_and_keeps_progress(self):
        run_sync(full=True, client=self.client_with(masterclasses=[masterclass_page()]))
        assignment = self.assign(status="in_progress", progress=60)

        trashed = masterclass_page(edited="2026-12-04T10:00:00.000Z")
        trashed["in_trash"] = True
        run_sync(client=self.client_with(masterclasses=[trashed]))

        masterclass = NotionMasterclass.objects.get()
        self.assertTrue(masterclass.archived)
        assignment.refresh_from_db()
        self.assertEqual(assignment.progress, 60)

        # Restored in Notion: un-archived on the next sync, progress intact.
        run_sync(client=self.client_with(masterclasses=[
            masterclass_page(edited="2026-12-05T10:00:00.000Z")
        ]))
        self.assertFalse(NotionMasterclass.objects.get().archived)

    def test_full_sync_prune_archives_masterclasses_instead_of_deleting(self):
        run_sync(full=True, client=self.client_with(masterclasses=[masterclass_page()]))
        self.assign(status="completed", progress=100)

        # e.g. a wrong data source ID: Notion returns nothing at all.
        run_sync(full=True, client=self.client_with(masterclasses=[]))

        self.assertTrue(NotionMasterclass.objects.get().archived)
        from masterclasses.models import MasterclassAssignment

        self.assertEqual(MasterclassAssignment.objects.get().progress, 100)

    def test_trashed_page_is_removed(self):
        run_sync(full=True, client=self.client_with())
        trashed = task_page()
        trashed["in_trash"] = True
        run_sync(client=self.client_with(tasks=[trashed]))
        self.assertFalse(NotionTask.objects.exists())

    def test_archived_tasks_are_hidden_from_services(self):
        run_sync(full=True, client=self.client_with(tasks=[task_page(status="Archived")]))
        self.assertFalse(tasks_for_user(self.lead).exists())

    def test_lock_prevents_parallel_runs(self):
        cache.add("notion_sync:lock", "1", 60)
        with self.assertRaises(SyncAlreadyRunning):
            run_sync(client=self.client_with())

    def test_error_is_recorded_and_lock_released(self):
        class Broken:
            def query_data_source(self, *a, **k):
                raise NotionError("Notion returned HTTP 500")
                yield  # pragma: no cover

        with self.assertRaises(NotionError):
            run_sync(client=Broken())
        self.assertIn("500", NotionSyncState.objects.get(source="teams").last_error)
        self.assertIsNone(cache.get("notion_sync:lock"))

    def test_garbage_ids_are_ignored(self):
        bad = task_page()
        bad["id"] = "../../etc"
        run_sync(full=True, client=self.client_with(tasks=[bad]))
        self.assertFalse(NotionTask.objects.exists())


class ParsingTests(SimpleTestCase):
    def test_prop_lookup_ignores_spacing_and_case(self):
        self.assertEqual(parsing.relation_ids(task_page(), "Team"), [TEAM_ID])

    def test_bad_values_do_not_crash(self):
        page = {"properties": {
            "Calendar duration": {"type": "date", "date": {"start": "not-a-date"}},
            "Total s": {"type": "rollup", "rollup": {"type": "number", "number": "7200"}},
            "Team": {"type": "relation", "relation": [{"id": "zzz"}]},
        }}
        self.assertEqual(parsing.date_range(page, "Calendar duration"), (None, None))
        self.assertIsNone(parsing.number_value(page, "Total s"))
        self.assertEqual(parsing.relation_ids(page, "Team"), [])

    def test_page_url_only_allows_notion(self):
        self.assertEqual(parsing.page_url({"url": "https://www.notion.so/abc"}), "https://www.notion.so/abc")
        self.assertEqual(parsing.page_url({"url": "https://evil.example/notion.so"}), "")
        self.assertEqual(parsing.page_url({"url": "javascript:alert(1)"}), "")


@override_settings(NOTION_API_TOKEN="secret-test-token", NOTION_HTTP_TIMEOUT_SECONDS=1)
class ClientTests(SimpleTestCase):
    def response(self, status, body=None, headers=None):
        r = mock.Mock()
        r.status_code = status
        r.headers = headers or {}
        r.json.return_value = body or {}
        return r

    def test_paginates_and_sends_headers(self):
        session = mock.Mock()
        session.post.side_effect = [
            self.response(200, {"results": [{"object": "page", "id": "a"}], "has_more": True, "next_cursor": "c1"}),
            self.response(200, {"results": [{"object": "page", "id": "b"}], "has_more": False}),
        ]
        client = NotionClient(session=session, sleep=lambda s: None)
        ids = [p["id"] for p in client.query_data_source(
            "ds", edited_since=datetime(2026, 12, 1, tzinfo=dt_timezone.utc))]
        self.assertEqual(ids, ["a", "b"])
        first_kwargs = session.post.call_args_list[0].kwargs
        self.assertEqual(first_kwargs["headers"]["Authorization"], "Bearer secret-test-token")
        self.assertIn("Notion-Version", first_kwargs["headers"])
        self.assertIn("filter", first_kwargs["json"])
        self.assertEqual(session.post.call_args_list[1].kwargs["json"]["start_cursor"], "c1")

    def test_retries_429_then_succeeds(self):
        session = mock.Mock()
        session.post.side_effect = [
            self.response(429, headers={"Retry-After": "0"}),
            self.response(200, {"results": [], "has_more": False}),
        ]
        client = NotionClient(session=session, sleep=lambda s: None)
        self.assertEqual(list(client.query_data_source("ds")), [])
        self.assertEqual(session.post.call_count, 2)

    def test_errors_never_leak_token(self):
        session = mock.Mock()
        session.post.return_value = self.response(401, {"code": "unauthorized"})
        client = NotionClient(session=session, sleep=lambda s: None)
        with self.assertRaises(NotionError) as ctx:
            list(client.query_data_source("ds"))
        self.assertNotIn("secret-test-token", str(ctx.exception))
        self.assertIn("401", str(ctx.exception))

    @override_settings(NOTION_API_TOKEN="")
    def test_requires_token(self):
        with self.assertRaises(NotionError):
            NotionClient()


class AdminApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create(username="u", email="u@example.test", password_hash="x")
        self.admin = User.objects.create(username="a", email="a@example.test", password_hash="x")
        UserRole.objects.create(user=self.admin, role=Role.objects.get_or_create(name="admin")[0])

    def auth(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")

    def test_status_is_admin_only(self):
        self.assertEqual(self.client.get("/api/integrations/notion/status/").status_code, 401)
        self.auth(self.user)
        self.assertEqual(self.client.get("/api/integrations/notion/status/").status_code, 403)
        self.auth(self.admin)
        data = self.client.get("/api/integrations/notion/status/").json()
        self.assertIn("counts", data)
        self.assertNotIn("token", str(data).lower())

    @override_settings(NOTION_MASTERCLASSES_DATA_SOURCE_ID="secret-looking-ds-id")
    def test_status_reports_masterclass_mirror(self):
        NotionMasterclass.objects.create(notion_id=MASTERCLASS_ID, name="M")
        self.auth(self.admin)
        data = self.client.get("/api/integrations/notion/status/").json()
        self.assertEqual(data["counts"]["masterclasses"], 1)
        self.assertEqual(data["counts"]["masterclasses_archived"], 0)
        self.assertIs(data["masterclasses_configured"], True)
        # Only a flag: the configured ID itself is never echoed.
        self.assertNotIn("secret-looking-ds-id", str(data))

    @override_settings(NOTION_API_TOKEN="")
    def test_sync_unconfigured_is_503(self):
        self.auth(self.admin)
        self.assertEqual(self.client.post("/api/integrations/notion/sync/", {}, format="json").status_code, 503)

    @override_settings(NOTION_API_TOKEN="t")
    def test_sync_queues_task(self):
        self.auth(self.admin)
        with mock.patch("notion_sync.tasks.sync_notion.delay") as delay:
            response = self.client.post("/api/integrations/notion/sync/", {"full": True}, format="json")
        self.assertEqual(response.status_code, 202)
        delay.assert_called_once_with(True)
        self.auth(self.user)
        self.assertEqual(self.client.post("/api/integrations/notion/sync/", {}, format="json").status_code, 403)

    @override_settings(NOTION_API_TOKEN="t")
    def test_sync_rejects_non_boolean(self):
        self.auth(self.admin)
        response = self.client.post("/api/integrations/notion/sync/", {"full": "yes"}, format="json")
        self.assertEqual(response.status_code, 400)
