"""M2's access library wired to FloBrain's users, teams and memory spaces.

Owner seat: M3 (the wiring). The S1.2 acceptance skeleton, ``test_s1_2_authz.py``, is M2's
and stays skipped here. These tests run M2's real code on FloBrain's real tables.
Invented people only.
"""
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView
from rest_framework.response import Response

from teams.models import Team, TeamMember
from universal_memory.api.scope import UMContextMixin
from universal_memory.core.access import resolve as m2_resolve
from universal_memory.core.access.filters import own_space
from universal_memory.core.directory import FloBrainDirectory
from universal_memory.core.django_db import DjangoDatabase
from universal_memory.models import ImportJob, MemoryCandidate, MemorySpace
from universal_memory.models.memories import claim_hash
from universal_memory.services import authz
from universal_memory.services.authz import (
    ALL_SCOPES, EXPORT, PROPOSE, READ, SEARCH,
    NotAMember, NotAuthenticated, ScopeDenied,
)
from universal_memory.services.domain import MemoryDomainService
from users.jwt_utils import make_access_token
from users.models import User

MEMBER_SCOPES = {READ, SEARCH, PROPOSE, EXPORT}
INTERN_SCOPES = {READ, SEARCH}


class WiringTestCase(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")  # lead of Red
        self.carl = User.objects.create(email="carl@example.test")  # member of Red
        self.dora = User.objects.create(email="dora@example.test")  # intern of Red
        self.eve = User.objects.create(email="eve@example.test")  # in no team
        self.red = Team.objects.create(name="Red", created_by=self.anna)
        self.blue = Team.objects.create(name="Blue", created_by=self.eve)
        for user, role in ((self.anna, "lead"), (self.carl, "member"), (self.dora, "intern")):
            TeamMember.objects.create(team=self.red, user=user, role=role)


class ResolveTests(WiringTestCase):
    def test_personal_space_is_made_once_with_every_right(self):
        first = authz.resolve_personal_space(self.anna)
        second = authz.resolve_personal_space(self.anna)
        self.assertEqual(first.space_id, second.space_id)
        self.assertEqual(first.scopes, ALL_SCOPES)
        self.assertEqual((first.org_id, first.role, first.space_kind), (None, None, "personal"))
        self.assertEqual(MemorySpace.objects.filter(owner_user=self.anna, kind="personal").count(), 1)

    def test_the_team_role_decides_the_rights(self):
        expected = {self.anna: ALL_SCOPES, self.carl: MEMBER_SCOPES, self.dora: INTERN_SCOPES}
        spaces = set()
        for user, scopes in expected.items():
            ctx = authz.resolve_org_space(user, self.red.id)
            self.assertEqual(ctx.scopes, scopes)
            self.assertEqual((ctx.org_id, ctx.space_kind), (self.red.id, "organization"))
            spaces.add(ctx.space_id)
        self.assertEqual(len(spaces), 1)
        self.assertEqual(authz.resolve_personal_space(self.anna).team_ids, frozenset({self.red.id}))

    def test_strangers_and_unknown_teams_get_the_same_404(self):
        answers = set()
        for user, team_id in ((self.eve, self.red.id), (self.anna, self.blue.id), (self.anna, 999_999)):
            with self.assertRaises(NotAMember) as caught:
                authz.resolve_org_space(user, team_id)
            answers.add((caught.exception.status, caught.exception.code, str(caught.exception)))
        self.assertEqual(answers, {(404, "not_found", "Not found.")})

    def test_no_team_space_is_made_for_a_stranger(self):
        with self.assertRaises(NotAMember):
            authz.resolve_org_space(self.eve, self.red.id)
        self.assertFalse(MemorySpace.objects.filter(owner_team=self.red).exists())

    def test_team_policy_only_takes_rights_away(self):
        authz.resolve_org_space(self.anna, self.red.id)
        MemorySpace.objects.filter(owner_team=self.red).update(
            access_policy={"member": ["memory:read", "memory:admin"]}
        )
        self.assertEqual(authz.resolve_org_space(self.carl, self.red.id).scopes, {READ})

    def test_a_deleted_account_cannot_be_used(self):
        ctx = authz.resolve_personal_space(self.eve)
        self.eve.delete()
        with self.assertRaises(NotAuthenticated):
            authz.recheck(ctx)


class RevocationTests(WiringTestCase):
    def test_removed_member_is_refused_on_recheck(self):
        ctx = authz.resolve_org_space(self.carl, self.red.id)
        TeamMember.objects.filter(team=self.red, user=self.carl).delete()
        with self.assertRaises(NotAMember):
            authz.recheck(ctx)

    def test_lowered_role_lowers_rights_and_raised_role_adds_none(self):
        ctx = authz.resolve_org_space(self.carl, self.red.id)
        TeamMember.objects.filter(team=self.red, user=self.carl).update(role="intern")
        self.assertEqual(authz.recheck(ctx).scopes, INTERN_SCOPES)
        TeamMember.objects.filter(team=self.red, user=self.carl).update(role="lead")
        self.assertEqual(authz.recheck(ctx).scopes, MEMBER_SCOPES)

    def test_job_payload_carries_ids_only_and_is_rebuilt_from_today(self):
        ctx = authz.resolve_org_space(self.carl, self.red.id)
        payload = authz.job_payload(ctx)
        self.assertNotIn("scopes", payload)
        self.assertNotIn("role", payload)
        self.assertEqual(authz.from_job(payload).scopes, MEMBER_SCOPES)
        TeamMember.objects.filter(team=self.red, user=self.carl).delete()
        with self.assertRaises(NotAMember):
            authz.from_job(payload)


class ScopedQuerysetTests(WiringTestCase):
    def job(self, ctx, user):
        return ImportJob.objects.create(
            space_id=ctx.space_id, created_by=user, method="paste", source_provider="chatgpt"
        )

    def test_querysets_return_only_the_callers_space(self):
        anna, eve = authz.resolve_personal_space(self.anna), authz.resolve_personal_space(self.eve)
        mine, theirs = self.job(anna, self.anna), self.job(eve, self.eve)
        self.assertEqual(list(authz.jobs_qs(anna)), [mine])
        self.assertEqual(list(authz.jobs_qs(eve)), [theirs])
        self.assertFalse(authz.jobs_qs(anna).filter(id=theirs.id).exists())

    def test_a_reader_other_than_the_user_gets_no_rows(self):
        anna = authz.resolve_personal_space(self.anna)
        self.job(anna, self.anna)
        # FloBrain has no buddy registry yet: the buddy gets a context with memory off.
        buddy = m2_resolve.resolve_buddy(self.anna.id, "buddy-1", FloBrainDirectory())
        self.assertFalse(buddy.memory_on)
        for qs in (authz.jobs_qs, authz.candidates_qs, authz.events_qs, authz.memories_qs):
            self.assertFalse(qs(buddy).exists())

    def test_domain_service_accepts_the_context_and_revoked_memories_are_hidden(self):
        ctx = authz.resolve_personal_space(self.anna)
        job = self.job(ctx, self.anna)
        claim = {"kind": "preference", "subject": "user", "predicate": "drinks", "value": "oolong"}
        quote = "I drink oolong"
        candidate = MemoryCandidate.objects.create(
            space_id=ctx.space_id, import_job=job, claim_type="explicit", confidence=0.9,
            dedup_key=claim_hash(**claim), **claim,
            evidence=[{"record_id": "c1", "message_id": "m1", "conversation_id": "c1", "provider": "chatgpt",
                       "span_start": 0, "span_end": len(quote), "quote": quote}],
        )
        service = MemoryDomainService()
        result = service.approve_candidate(ctx, candidate.id, actor_id=self.anna.id)
        memory_id = result.memory_id
        self.assertTrue(authz.memories_qs(ctx).filter(id=memory_id).exists())
        service.revoke_memory(ctx, memory_id, actor_id=self.anna.id)
        self.assertFalse(authz.memories_qs(ctx).filter(id=memory_id).exists())


class DjangoDatabaseTests(WiringTestCase):
    def test_m2_where_clause_runs_with_named_parameters(self):
        anna, eve = authz.resolve_personal_space(self.anna), authz.resolve_personal_space(self.eve)
        ImportJob.objects.create(space_id=anna.space_id, created_by=self.anna, method="paste", source_provider="chatgpt")
        ImportJob.objects.create(space_id=eve.space_id, created_by=self.eve, method="paste", source_provider="chatgpt")
        where = own_space(anna)
        # SQLite stores UUIDs as 32 hex characters; Postgres compares the uuid type.
        params = {k: v.replace("-", "") for k, v in where.params.items()}
        rows = DjangoDatabase().query(f"SELECT created_by_id FROM um_import_jobs WHERE {where.sql}", params)
        self.assertEqual(len(rows), 1)


def _token(user):
    return {"HTTP_AUTHORIZATION": f"Bearer {make_access_token(str(user.id))}"}


class ProbeView(UMContextMixin, APIView):
    required_scope = {"GET": READ, "POST": PROPOSE}

    def get(self, request, org_id=None):
        return Response({"space_id": str(self.ctx.space_id)})

    post = get


class MixinTests(WiringTestCase):
    factory = APIRequestFactory()

    def call(self, method, user=None, org_id=None, data=None):
        request = getattr(self.factory, method)("/probe/", data or {}, format="json", **(_token(user) if user else {}))
        return ProbeView.as_view()(request, **({"org_id": org_id} if org_id else {}))

    def test_no_login_is_401_in_the_envelope(self):
        response = self.call("get")
        self.assertEqual((response.status_code, response.data["code"]), (401, "authentication_required"))

    def test_stranger_gets_404_for_a_team(self):
        response = self.call("get", self.eve, org_id=self.red.id)
        self.assertEqual((response.status_code, response.data["code"]), (404, "not_found"))

    def test_missing_scope_is_403(self):
        response = self.call("post", self.dora, org_id=self.red.id)
        self.assertEqual((response.status_code, response.data["code"]), (403, "forbidden"))
        self.assertEqual(self.call("get", self.dora, org_id=self.red.id).status_code, 200)

    def test_method_not_in_the_scope_map_is_refused(self):
        response = self.call("delete", self.anna)
        self.assertEqual(response.status_code, 404)

    def test_body_cannot_choose_the_space(self):
        other = authz.resolve_personal_space(self.eve).space_id
        response = self.call("post", self.anna, data={"space_id": str(other), "owner": str(self.eve.id)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["space_id"], str(authz.resolve_personal_space(self.anna).space_id))


class CopyIsUnchangedTests(SimpleTestCase):
    def test_scope_denied_is_raised_by_require_scope(self):
        ctx = m2_resolve.AuthContext(
            None, None, None, None, None, frozenset({SEARCH}), reader="website", ceiling=0
        )
        with self.assertRaises(ScopeDenied):
            authz.require_scope(ctx, READ)
