"""Universal Memory tests for S1.5

Owner seat: M3. Roadmap task(s): S1.5.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.

``test_concurrent_approvals_no_duplicates`` moved to ``S15ConcurrentReviewTests``: it needs
real transactions and row locks, so it runs on Postgres only, like M1's concurrency tests.
"""
import threading
from unittest import skipUnless

from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryCategory, MemoryEvent
from universal_memory.models.memories import claim_hash
from universal_memory.services import authz, ingestion
from users.jwt_utils import make_access_token
from users.models import User

ME = "/api/v2/me/memory"


def make_review(ctx, values=("Python",), *, claim_type="explicit", failed_parts=0):
    """A job waiting for review with one candidate per value. Invented claims only."""
    job, _ = ingestion.create_import_job(ctx, {"method": "paste", "content": "x", "source_provider": "other"})
    ImportJob.objects.filter(id=job.id).update(state="review_required", progress={"failed": failed_parts})
    candidates = []
    for value in values:
        claim = {"kind": "preference", "subject": "user", "predicate": "prefers", "value": value}
        candidates.append(MemoryCandidate.objects.create(
            space_id=ctx.space_id, import_job_id=job.id, claim_type=claim_type, confidence=0.9,
            dedup_key=claim_hash(**claim), category="Work", **claim,
            evidence=[{"record_id": "r", "message_id": "1", "conversation_id": "r", "provider": "other",
                       "span_start": 0, "span_end": 1, "quote": "x"}],
        ))
    return job, candidates


@override_settings(ROOT_URLCONF="universal_memory.urls_testing")
class ReviewTestCase(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")  # lead of Red
        self.carl = User.objects.create(email="carl@example.test")  # member of Red
        self.eve = User.objects.create(email="eve@example.test")  # in no team
        self.red = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=self.red, user=self.anna, role="lead")
        TeamMember.objects.create(team=self.red, user=self.carl, role="member")
        self.ctx = authz.resolve_personal_space(self.anna)

    def as_(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
        return client

    def act(self, candidate, action, body=None, user=None, prefix=ME):
        return self.as_(user or self.anna).post(f"{prefix}/candidates/{candidate.id}/{action}/", body or {}, format="json")

    def job(self, job):
        return ImportJob.objects.get(id=job.id)


class S15CandidateReviewTests(ReviewTestCase):
    def test_unapproved_candidates_not_canonical(self):
        """S1.5: Unapproved candidates do not become active canonical memories."""
        job, (a, b, c, d) = make_review(self.ctx, ("A", "B", "C", "D"))
        self.as_(self.anna).patch(f"{ME}/candidates/{a.id}/", {"tags": ["x"]}, format="json")
        self.act(b, "reject")
        self.act(c, "skip")
        self.act(d, "defer")
        self.assertEqual(CanonicalMemory.objects.count(), 0)
        self.assertEqual(self.job(job).state, "review_required")  # a and d are still open

    def test_unauthorized_user_cannot_approve(self):
        """S1.5: Unauthorized users cannot approve candidates."""
        team_ctx = authz.resolve_org_space(self.anna, self.red.id)
        _, (team_candidate,) = make_review(team_ctx)
        _, (mine,) = make_review(self.ctx)
        team = f"/api/v2/orgs/{self.red.id}/memory"
        cases = [
            (self.act(team_candidate, "approve", user=self.carl, prefix=team), 403),  # member: no memory:approve
            (self.act(team_candidate, "approve", user=self.eve, prefix=team), 404),  # stranger
            (self.act(mine, "approve", user=self.eve), 404),  # another user's candidate
            (self.act(team_candidate, "approve", user=self.anna), 404),  # right person, wrong space
            (self.as_(self.carl).patch(f"{team}/candidates/{team_candidate.id}/", {"tags": ["x"]}, format="json"), 403),
            (APIClient().post(f"{ME}/candidates/{mine.id}/approve/", {}, format="json"), 401),
        ]
        for response, expected in cases:
            self.assertEqual(response.status_code, expected)
        self.assertEqual(CanonicalMemory.objects.count(), 0)
        self.assertEqual(MemoryCandidate.objects.filter(status="pending").count(), 2)

    def test_approval_is_idempotent(self):
        """S1.5: Approval is idempotent."""
        job, (candidate,) = make_review(self.ctx)
        first, again = self.act(candidate, "approve"), self.act(candidate, "approve")
        self.assertEqual((first.status_code, again.status_code), (200, 200))
        self.assertEqual(first.data["memory_id"], again.data["memory_id"])
        self.assertEqual((first.data["outcome"], first.data["candidate"]["status"]), ("applied", "applied"))
        self.assertEqual(CanonicalMemory.objects.count(), 1)
        self.assertEqual(self.job(job).state, "completed")  # the second call did not move it again

    def test_batch_partial_failures_reported(self):
        """S1.5: Partial batch failures are reported accurately."""
        job, (a, b, c, d) = make_review(self.ctx, ("A", "B", "C", "D"))
        self.act(a, "approve")  # stored before the batch
        _, (twin,) = make_review(self.ctx, ("A",))  # the same claim in another job
        other_job, (elsewhere,) = make_review(self.ctx, ("E",))
        decisions = [
            {"candidate_id": str(b.id), "action": "approve", "edits": {"tags": ["x"]}},
            {"candidate_id": str(c.id), "action": "reject", "reason": "wrong"},
            {"candidate_id": str(a.id), "action": "reject"},  # already decided
            {"candidate_id": "00000000-0000-0000-0000-000000000009", "action": "approve"},  # no such candidate
            {"candidate_id": str(elsewhere.id), "action": "approve"},  # another job's candidate
            {"candidate_id": str(d.id), "action": "skip"},
        ]
        response = self.as_(self.anna).post(f"{ME}/imports/{job.id}/candidates/batch/", {"decisions": decisions},
                                            format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["counts"], {"approved": 1, "applied": 1, "skipped": 1, "rejected": 1,
                                                   "conflicted": 0, "failed": 3})
        self.assertEqual([(r["outcome"], r.get("error")) for r in response.data["results"]], [
            ("applied", None), ("rejected", None), ("failed", "invalid_state_transition"),
            ("failed", "not_found"), ("failed", "not_found"), ("skipped", None),
        ])
        self.assertEqual(self.job(job).state, "completed")
        self.assertEqual(MemoryCandidate.objects.get(id=elsewhere.id).status, "pending")
        twin_result = self.as_(self.anna).post(
            f"{ME}/imports/{twin.import_job_id}/candidates/batch/",
            {"decisions": [{"candidate_id": str(twin.id), "action": "approve"}]}, format="json")
        self.assertEqual(twin_result.data["counts"]["skipped"], 1)  # duplicate claim: no second memory
        self.assertEqual(CanonicalMemory.objects.filter(value="A").count(), 1)


@skipUnless(connection.vendor == "postgresql", "needs row locks: run on Postgres")
class S15ConcurrentReviewTests(TransactionTestCase):
    def test_concurrent_approvals_no_duplicates(self):
        """S1.5: Concurrent approvals do not create duplicate canonical records."""
        from universal_memory.services import review

        anna = User.objects.create(email="anna@example.test")
        ctx = authz.resolve_personal_space(anna)
        _, (candidate, other) = make_review(ctx, ("Python", "Rust"))
        calls = [candidate, candidate, candidate, other]
        barrier, results = threading.Barrier(len(calls)), []

        def run(target):
            try:
                barrier.wait(timeout=10)
                results.append(review.approve(ctx, target.id, actor_id=anna.id)[1].memory_id)
            except Exception as error:  # a lost race must be a clean refusal, never a second memory
                results.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=(c,)) for c in calls]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(CanonicalMemory.objects.count(), 2)
        self.assertEqual(MemoryCandidate.objects.filter(status="applied").count(), 2)
        self.assertEqual(len({r for r in results if not isinstance(r, Exception)}), 2)


class S15ReviewFlowTests(ReviewTestCase):
    def test_the_job_ends_when_nothing_is_left_to_decide(self):
        job, (a, b) = make_review(self.ctx, ("A", "B"))
        self.act(a, "approve")
        self.assertEqual((self.job(job).state, self.job(job).counts["applied"]), ("review_required", 1))
        self.act(b, "reject", {"reason": "not true"})
        finished = self.job(job)
        self.assertEqual(finished.state, "completed")
        self.assertEqual({k: finished.counts[k] for k in ("approved", "applied", "rejected")},
                         {"approved": 1, "applied": 1, "rejected": 1})
        moves = list(MemoryEvent.objects.filter(import_job=job, event_type="job.state_changed")
                     .order_by("id").values_list("payload__to", flat=True))
        self.assertEqual(moves, ["committing", "review_required", "completed"])
        self.assertEqual(MemoryCandidate.objects.get(id=b.id).review_note, "not true")

    def test_failed_parts_end_the_job_as_partially_completed(self):
        job, (a,) = make_review(self.ctx, failed_parts=1)
        self.act(a, "approve")
        self.assertEqual(self.job(job).state, "partially_completed")

    def test_deferred_keeps_the_job_open(self):
        job, (a,) = make_review(self.ctx)
        self.act(a, "defer")
        self.assertEqual(self.job(job).state, "review_required")
        self.assertEqual(self.act(a, "approve").status_code, 200)
        self.assertEqual(self.job(job).state, "completed")

    def test_decisions_are_repeatable_but_not_reversible(self):
        job, (a, b) = make_review(self.ctx, ("A", "B"))
        self.assertEqual(self.act(a, "reject").status_code, 200)
        self.assertEqual(self.act(a, "reject").status_code, 200)
        response = self.act(a, "approve")
        self.assertEqual((response.status_code, response.data["code"]), (409, "invalid_state_transition"))
        ingestion.cancel_job(self.ctx, job.id)
        self.assertEqual(self.act(b, "approve").status_code, 409)

    def test_space_keep_change_or_name_a_new_one(self):
        _, (a, b, c) = make_review(self.ctx, ("A", "B", "C"))
        url = f"{ME}/candidates/{{}}/"
        client = self.as_(self.anna)
        self.assertEqual(client.patch(url.format(a.id), {"category": "Academics"}, format="json").data["category"],
                         "Academics")
        unknown = client.patch(url.format(b.id), {"category": "Coding"}, format="json")
        self.assertEqual((unknown.status_code, unknown.data["code"]), (400, "validation_error"))
        named = client.patch(url.format(b.id), {"category": "Coding", "space_is_new": True}, format="json")
        self.assertEqual((named.status_code, named.data["space_is_new"]), (200, True))
        self.assertFalse(MemoryCategory.objects.filter(space_id=self.ctx.space_id, name="Coding").exists())
        wording = client.patch(url.format(c.id), {"value": "Go"}, format="json")
        self.assertEqual(wording.status_code, 400)
        for candidate, space in ((a, "Academics"), (b, "Coding"), (c, "Work")):
            memory_id = self.act(candidate, "approve").data["memory_id"]
            self.assertEqual(CanonicalMemory.objects.get(id=memory_id).category.name, space)

    def test_a_rewrite_at_approval_counts_as_the_users_own(self):
        _, (a,) = make_review(self.ctx, claim_type="inferred")
        response = self.act(a, "approve", {"edits": {"value": "Python 3"}})
        memory = CanonicalMemory.objects.get(id=response.data["memory_id"])
        self.assertEqual((memory.value, memory.verification_status), ("Python 3", "user_confirmed"))
        forged = self.act(make_review(self.ctx, ("Z",))[1][0], "approve", {"edits": {"status": "applied"}})
        self.assertEqual(forged.status_code, 400)

    def test_list_is_scoped_and_filtered(self):
        job, (a, _) = make_review(self.ctx, ("A", "B"))
        self.act(a, "reject")
        client = self.as_(self.anna)
        self.assertEqual(client.get(f"{ME}/imports/{job.id}/candidates/").data["pagination"]["count"], 2)
        self.assertEqual(len(client.get(f"{ME}/imports/{job.id}/candidates/", {"status": "pending"}).data["results"]), 1)
        self.assertEqual(self.as_(self.eve).get(f"{ME}/imports/{job.id}/candidates/").status_code, 404)
        self.assertEqual(self.as_(self.eve).get(f"{ME}/candidates/{a.id}/").status_code, 404)


class S15BatchRulesTests(ReviewTestCase):
    def post(self, job, decisions, user=None, prefix=ME):
        return self.as_(user or self.anna).post(f"{prefix}/imports/{job.id}/candidates/batch/",
                                                {"decisions": decisions}, format="json")

    def test_malformed_batches_are_refused_whole(self):
        job, (a,) = make_review(self.ctx)
        one = {"candidate_id": str(a.id), "action": "approve"}
        for decisions in ([], [one] * 201, [{**one, "action": "reject", "edits": {"tags": ["x"]}}],
                          [{**one, "status": "applied"}], [{**one, "action": "ZZ-MARKER"}]):
            with self.subTest(size=len(decisions)):
                response = self.post(job, decisions)
                self.assertEqual((response.status_code, response.data["code"]), (400, "validation_error"))
                self.assertNotIn("ZZ-MARKER", response.content.decode())
        self.assertEqual(MemoryCandidate.objects.get(id=a.id).status, "pending")

    def test_only_reviewers_of_the_space_may_send_a_batch(self):
        team_ctx = authz.resolve_org_space(self.anna, self.red.id)
        job, (a,) = make_review(team_ctx)
        team = f"/api/v2/orgs/{self.red.id}/memory"
        one = [{"candidate_id": str(a.id), "action": "approve"}]
        self.assertEqual(self.post(job, one, self.carl, team).status_code, 403)
        self.assertEqual(self.post(job, one, self.eve, team).status_code, 404)
        self.assertEqual(self.post(job, one, self.anna).status_code, 404)  # personal route, team job
        self.assertEqual(self.post(job, one, self.anna, team).data["counts"]["applied"], 1)


class SpacesTests(ReviewTestCase):
    def spaces(self, user=None, prefix=ME):
        return self.as_(user or self.anna).get(f"{prefix}/spaces/")

    def rename(self, space_id, body, user=None, prefix=ME):
        return self.as_(user or self.anna).patch(f"{prefix}/spaces/{space_id}/", body, format="json")

    def by_name(self, name):
        return MemoryCategory.objects.get(space_id=self.ctx.space_id, name=name)

    def test_the_list_shows_the_owners_spaces_with_counts(self):
        _, (a,) = make_review(self.ctx)
        self.act(a, "approve")  # filed under Work
        rows = {row["name"]: row["memory_count"] for row in self.spaces().data["results"]}
        self.assertEqual(set(rows), {"About me", "Academics", "Work", "Home", "Health", "Money", "Other"})
        self.assertEqual((rows["Work"], rows["Home"]), (1, 0))
        self.assertEqual(self.spaces(self.eve).data["results"][0]["memory_count"], 0)  # Eve's own starters
        self.assertEqual(self.spaces(self.eve, f"/api/v2/orgs/{self.red.id}/memory").status_code, 404)

    def test_renaming_a_space_moves_all_its_memories(self):
        _, candidates = make_review(self.ctx, ("A", "B"))
        memory_ids = [self.act(c, "approve").data["memory_id"] for c in candidates]
        work = self.by_name("Work")
        response = self.rename(work.id, {"name": "  My   Job "})
        self.assertEqual((response.status_code, response.data["name"], response.data["memory_count"]), (200, "My Job", 2))
        self.assertEqual({CanonicalMemory.objects.get(id=m).category.name for m in memory_ids}, {"My Job"})
        self.assertEqual(self.rename(work.id, {"name": "my job"}).status_code, 200)  # its own name, new casing
        self.assertFalse(MemoryEvent.objects.filter(payload__icontains="Job").exists())

    def test_rename_rules(self):
        home, other, about = self.by_name("Home"), self.by_name("Other"), self.by_name("About me")
        cases = [
            (self.rename(home.id, {"name": "health"}), 400),  # another space has it
            (self.rename(about.id, {"name": "Me"}), 400),  # fixed name
            (self.rename(other.id, {"name": "Misc"}), 400),  # fixed name
            (self.rename(other.id, {"description": "Unsorted things."}), 200),  # its description may change
            (self.rename(home.id, {}), 400),
            (self.rename(home.id, {"name": "x" * 65}), 400),
            (self.rename(home.id, {"owner": "x"}), 400),
            (self.rename(self.by_name("Money").id, {"name": "Finance"}, user=self.eve), 404),  # Anna's space
        ]
        for response, expected in cases:
            self.assertEqual(response.status_code, expected)
        self.assertEqual(self.by_name("Other").description, "Unsorted things.")
        self.assertTrue(MemoryCategory.objects.filter(space_id=self.ctx.space_id, name="Home").exists())

    def test_in_a_team_only_the_lead_renames(self):
        team_ctx = authz.resolve_org_space(self.anna, self.red.id)
        _, (a,) = make_review(team_ctx)
        team = f"/api/v2/orgs/{self.red.id}/memory"
        self.act(a, "approve", {"edits": {"category": "Launch", "space_is_new": True}}, prefix=team)
        launch = MemoryCategory.objects.get(space_id=team_ctx.space_id, name="Launch")
        self.assertEqual(len(self.spaces(self.carl, team).data["results"]), 1)  # members may read
        self.assertEqual(self.rename(launch.id, {"name": "Go-live"}, self.carl, team).status_code, 403)
        self.assertEqual(self.rename(launch.id, {"name": "Go-live"}, self.anna, team).status_code, 200)
