"""M3 buddy proposals (R11 M3 part, 03-CONTRACTS.md section 9.3): stored for review, counted, never trusted.

Owner seat: M3. The shared skeleton ``test_r11_...::test_buddy_proposal_stored_and_counted`` stays skipped
until M1 adds ``proposed_by_buddy`` and ``data_class`` to candidates (see the PR).
"""
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from universal_memory.core.access.resolve import BuddyGrant
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryEvent
from universal_memory.services import authz, review
from users.jwt_utils import make_access_token
from users.models import User

GRANT = "universal_memory.core.directory.FloBrainDirectory.buddy_grant"
ME = "/api/v2/me/memory/proposals/"
ON = BuddyGrant(True, 1, ("About me", "Other"), reads_personal=True, reads_org=True, proposes=True)


def suggestion(value="Python", **changes):
    return {"kind": "preference", "subject": "user", "predicate": "prefers", "value": value,
            "evidence": [{"conversation_id": "conv-1", "message_id": "m-7", "quote": f"I really like {value}"}],
            **changes}


@override_settings(ROOT_URLCONF="universal_memory.urls_testing", DEBUG=True)
class ProposalTests(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna)

    def post(self, candidates, grant=ON, url=ME, key=None, buddy="buddy-1", user=None):
        client = APIClient()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {make_access_token(str((user or self.anna).id))}",
                   "HTTP_X_BUDDY_ID": buddy}
        if key:
            headers["HTTP_IDEMPOTENCY_KEY"] = key
        client.credentials(**headers)
        with mock.patch(GRANT, return_value=grant):
            return client.post(url, {"candidates": candidates, "purpose": "propose_memory"}, format="json")

    def test_suggestions_wait_for_review_and_the_six_outcomes_are_counted(self):
        self.approve_existing("Rust")  # the user has this one already
        response = self.post([suggestion("Python"), suggestion("Python"), suggestion("Rust"),
                              suggestion("Go", evidence=[]), suggestion("Lua", kind="nonsense")])
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["counts"], {"approved": 0, "applied": 0, "skipped": 2, "rejected": 2,
                                                   "conflicted": 0, "failed": 0})
        job = ImportJob.objects.get(id=response.data["job_id"])
        self.assertEqual((job.method, job.state, job.input_ref), ("external_proposal", "review_required",
                                                                 "buddy:buddy-1"))
        self.assertEqual(job.policy_snapshot["data_class_floor"], 2)  # the buddy's 1, but never below D2
        candidate = MemoryCandidate.objects.get(import_job=job)
        self.assertEqual((candidate.value, candidate.requires_review, candidate.claim_type, candidate.status),
                         ("Python", True, "inferred", "pending"))
        self.assertEqual(candidate.evidence[0], {
            "record_id": "buddy:buddy-1:conv-1", "conversation_id": "conv-1", "message_id": "m-7",
            "provider": "other", "span_start": 0, "span_end": 20, "quote": "I really like Python",
            "verified": False, "buddy_id": "buddy-1"})
        self.assertFalse(CanonicalMemory.objects.filter(value="Python").exists())  # nothing before review
        event = MemoryEvent.objects.get(import_job=job, event_type="job.created")
        self.assertEqual(event.payload["buddy_id"], "buddy-1")
        self.assertNotIn("Python", str(event.payload))

    def approve_existing(self, value):
        """An active memory the user already has, through the normal import review."""
        from universal_memory.tests.test_s1_5_candidate_review import make_review

        _, (candidate,) = make_review(self.ctx, (value,))
        return review.approve(self.ctx, candidate.id, actor_id=self.anna.id)

    def test_the_user_approves_a_suggestion_through_the_normal_review(self):
        job_id = self.post([suggestion("Python")]).data["job_id"]
        candidate = MemoryCandidate.objects.get(import_job_id=job_id)
        _, done = review.approve(self.ctx, candidate.id, actor_id=self.anna.id)
        memory = CanonicalMemory.objects.get(id=done.memory_id)
        self.assertEqual((memory.value, memory.status), ("Python", "active"))
        self.assertEqual(memory.evidence.get().quote, "I really like Python")
        self.assertEqual(ImportJob.objects.get(id=job_id).state, "completed")

    def test_who_may_propose(self):
        one = [suggestion()]
        cases = [
            (self.post(one, grant=None), 403, "consent_required"),  # no grant: memory is off
            (self.post(one, grant=BuddyGrant(True, 1, (), reads_personal=True)), 403, "forbidden"),  # no propose
            (self.post(one, grant=BuddyGrant(True, 1, (), proposes=True)), 403, "access_denied"),  # not personal
            (self.post(one, url="/api/v2/orgs/999/memory/proposals/"), 404, "not_found"),
            (self.post(one, buddy=""), 401, "authentication_required"),
        ]
        for response, status, code in cases:
            self.assertEqual((response.status_code, response.data["code"]), (status, code))
        with override_settings(DEBUG=False):
            self.assertEqual(self.post(one).status_code, 401)
        self.assertFalse(ImportJob.objects.filter(method="external_proposal").exists())

    def test_a_team_lead_gets_team_suggestions_and_a_stranger_does_not(self):
        red = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=red, user=self.anna, role="lead")
        response = self.post([suggestion()], url=f"/api/v2/orgs/{red.id}/memory/proposals/")
        self.assertEqual(response.status_code, 202)
        job = ImportJob.objects.get(id=response.data["job_id"])
        self.assertEqual(job.space_id, authz.resolve_org_space(self.anna, red.id).space_id)
        eve = User.objects.create(email="eve@example.test")
        stranger = self.post([suggestion()], url=f"/api/v2/orgs/{red.id}/memory/proposals/", user=eve)
        self.assertEqual(stranger.status_code, 404)

    def test_a_buddy_cannot_set_owner_space_status_or_sensitivity(self):
        for name in ("owner", "space", "status", "sensitivity", "data_class", "proposed_by_buddy", "claim_type"):
            response = self.post([suggestion(**{name: "x"})])
            self.assertEqual((response.status_code, response.data["code"]), (400, "validation_error"), name)
        too_many = self.post([suggestion(f"v{n}") for n in range(51)])
        self.assertEqual(too_many.status_code, 400)
        self.assertFalse(ImportJob.objects.filter(method="external_proposal").exists())

    def test_nothing_new_fails_the_job_clearly(self):
        response = self.post([suggestion("Go", evidence=[])])
        job = ImportJob.objects.get(id=response.data["job_id"])
        self.assertEqual((job.state, job.error["code"], response.data["counts"]["rejected"]),
                         ("failed", "nothing_to_review", 1))

    def test_the_same_idempotency_key_returns_the_same_job(self):
        first = self.post([suggestion()], key="k-1")
        again = self.post([suggestion()], key="k-1")
        self.assertEqual((again.status_code, again.data), (202, first.data))
        self.assertEqual(MemoryCandidate.objects.filter(import_job_id=first.data["job_id"]).count(), 1)
        other = self.post([suggestion("Rust")], key="k-1")
        self.assertEqual((other.status_code, other.data["code"]), (409, "idempotency_conflict"))
