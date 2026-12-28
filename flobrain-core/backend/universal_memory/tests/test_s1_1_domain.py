"""Universal Memory tests for S1.1: the domain service (04-INTERFACES.md section 2).

Owner seat: M1. The API-level tests of the same behaviour belong to S1.5 and S1.6.
"""
import threading
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from unittest import mock, skipUnless

from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from universal_memory.models import (
    CanonicalMemory,
    ImportJob,
    MemoryCandidate,
    MemoryEvent,
    MemorySpace,
    SourceEvidence,
    claim_hash,
)
from universal_memory.services import domain
from universal_memory.services.domain import CandidateClaim, MemoryDomainService
from users.models import User

ALL_SCOPES = frozenset({"memory:propose", "memory:approve", "memory:update", "memory:delete"})
QUOTE = "I drink oolong-7731"


@dataclass(frozen=True)
class Ctx:
    """Stands in for AuthContext until M2's services/authz.py lands."""

    space_id: uuid.UUID
    scopes: frozenset = field(default=ALL_SCOPES)
    request_id: str = "req-1"


def make_space(email):
    user = User.objects.create(email=email)
    return user, MemorySpace.objects.create(kind="personal", owner_user=user)


def make_candidate(space, value="oolong", *, job=None, **fields):
    job = job or ImportJob.objects.create(
        space=space, created_by=space.owner_user, method="paste", source_provider="chatgpt"
    )
    claim = {"kind": "preference", "subject": "user", "predicate": "drinks", "value": value}
    evidence = [{
        "record_id": "conv-1", "message_id": "m-1", "conversation_id": "conv-1", "provider": "chatgpt",
        "span_start": 5, "span_end": 5 + len(QUOTE), "quote": QUOTE,
    }]
    return MemoryCandidate.objects.create(**{
        "space": space, "import_job": job, "claim_type": "explicit", "confidence": 0.9,
        "evidence": evidence, "dedup_key": claim_hash(**claim), **claim, **fields,
    })


class DomainTestCase(TestCase):
    def setUp(self):
        self.user, self.space = make_space("a@example.test")
        self.ctx = Ctx(self.space.id)
        self.service = MemoryDomainService()

    def approve(self, candidate, ctx=None, **edits):
        return self.service.approve_candidate(
            ctx or self.ctx, candidate.id, edits=edits or None, actor_id=self.user.id
        )

    def update(self, memory_id, changes, version=1, ctx=None):
        return self.service.update_memory(
            ctx or self.ctx, memory_id, changes=changes, expected_version=version, actor_id=self.user.id
        )

    def events(self):
        return list(MemoryEvent.objects.order_by("id").values_list("event_type", flat=True))


class ApproveCandidateTests(DomainTestCase):
    def test_writes_memory_evidence_and_events(self):
        candidate = make_candidate(self.space)
        result = self.approve(candidate)
        self.assertEqual((result.outcome, result.created), ("applied", True))
        memory = CanonicalMemory.objects.get()
        self.assertEqual(memory.id, result.memory_id)
        self.assertEqual((memory.space, memory.created_by, memory.value), (self.space, self.user, "oolong"))
        self.assertEqual(memory.verification_status, "user_confirmed")
        evidence = memory.evidence.get()
        self.assertEqual((evidence.quote, evidence.source_record_id, evidence.provider), (QUOTE, "conv-1", "chatgpt"))
        candidate.refresh_from_db()
        self.assertEqual((candidate.status, candidate.committed_memory), ("applied", memory))
        self.assertEqual(candidate.reviewed_by, self.user)
        self.assertEqual(self.events(), ["memory.created", "memory.approved"])
        for event in MemoryEvent.objects.all():
            self.assertEqual((event.actor, event.request_id), (self.user, "req-1"))
            self.assertNotIn("oolong", str(event.payload))

    def test_approving_twice_returns_the_same_memory(self):
        candidate = make_candidate(self.space)
        first, second = self.approve(candidate), self.approve(candidate)
        self.assertEqual((second.memory_id, second.outcome, second.created), (first.memory_id, "applied", False))
        self.assertEqual(CanonicalMemory.objects.count(), 1)
        self.assertEqual(len(self.events()), 2)

    def test_duplicate_claim_is_skipped(self):
        first = self.approve(make_candidate(self.space))
        duplicate = make_candidate(self.space, value="  OOLONG ")
        for _ in range(2):
            result = self.approve(duplicate)
            self.assertEqual((result.memory_id, result.outcome, result.created), (first.memory_id, "skipped", False))
        duplicate.refresh_from_db()
        self.assertEqual(duplicate.status, "skipped")
        self.assertEqual((CanonicalMemory.objects.count(), SourceEvidence.objects.count()), (1, 1))

    def test_closed_candidates_cannot_be_approved(self):
        for status in ("rejected", "skipped"):
            with self.subTest(status=status), self.assertRaises(domain.InvalidCandidateState):
                self.approve(make_candidate(self.space, status=status))
        self.assertFalse(CanonicalMemory.objects.exists())

    def test_only_explicit_or_rewritten_claims_are_user_confirmed(self):
        expected = {
            "explicit": "user_confirmed",
            "inferred": "inferred",
            "assistant_suggested": "assistant_suggested",
            "imported_summary": "imported_summary",
            "third_party": "unverified",
            "hypothetical": "unverified",
        }
        self.assertEqual(set(expected), set(MemoryCandidate.ClaimType.values))
        for claim_type, status in expected.items():
            with self.subTest(claim_type=claim_type):
                result = self.approve(make_candidate(self.space, claim_type, claim_type=claim_type))
                self.assertEqual(CanonicalMemory.objects.get(id=result.memory_id).verification_status, status)
        tagged = self.approve(make_candidate(self.space, "t", claim_type="hypothetical"), tags=["tea"])
        rewritten = self.approve(make_candidate(self.space, "r", claim_type="hypothetical"), value="sencha")
        self.assertEqual(CanonicalMemory.objects.get(id=tagged.memory_id).verification_status, "unverified")
        memory = CanonicalMemory.objects.get(id=rewritten.memory_id)
        self.assertEqual((memory.value, memory.verification_status), ("sencha", "user_confirmed"))

    def test_edits_cannot_set_backend_fields(self):
        for name in ("space", "sensitivity", "verification_status", "created_by", "data_class"):
            with self.subTest(name=name), self.assertRaises(domain.InvalidClaim) as caught:
                self.approve(make_candidate(self.space), **{name: "x"})
            self.assertEqual(list(caught.exception.errors), [name])

    def test_bad_evidence_is_refused(self):
        good = make_candidate(self.space).evidence[0]
        for change in (
            {"span_end": 6}, {"span_start": -1}, {"span_start": "5"}, {"record_id": ""},
            {"quote": None}, {"provider": "myspace"}, {"message_id": "x" * 256},
        ):
            with self.subTest(change=change), self.assertRaises(domain.InvalidClaim):
                self.approve(make_candidate(self.space, evidence=[{**good, **change}]))
        with self.assertRaises(domain.InvalidClaim):
            self.approve(make_candidate(self.space, evidence=[]))
        self.assertFalse(CanonicalMemory.objects.exists())

    def test_failure_rolls_everything_back(self):
        candidate = make_candidate(self.space)
        with mock.patch.object(domain, "record_event", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.approve(candidate)
        candidate.refresh_from_db()
        self.assertEqual(candidate.status, "pending")
        self.assertFalse(CanonicalMemory.objects.exists() or SourceEvidence.objects.exists())


class ScopeTests(DomainTestCase):
    def test_rows_of_another_space_do_not_exist(self):
        memory_id = self.approve(make_candidate(self.space)).memory_id
        pending = make_candidate(self.space, "sencha")
        _, other_space = make_space("b@example.test")
        other = Ctx(other_space.id)
        calls = (
            lambda: self.approve(pending, ctx=other),
            lambda: self.update(memory_id, {"value": "x"}, ctx=other),
            lambda: self.service.revoke_memory(other, memory_id, actor_id=self.user.id),
            lambda: self.service.supersede(other, memory_id, uuid.uuid4(), actor_id=self.user.id),
        )
        for call in calls:
            with self.assertRaises(domain.NotInScope):
                call()
        self.assertEqual(CanonicalMemory.objects.get().value, "oolong")

    def test_each_write_needs_its_scope(self):
        memory_id = self.approve(make_candidate(self.space)).memory_id
        candidate = make_candidate(self.space, "sencha")
        claim = CandidateClaim("fact", "user", "likes", "tea")
        calls = {
            "memory:approve": lambda ctx: self.approve(candidate, ctx=ctx),
            "memory:propose": lambda ctx: self.service.create_manual(ctx, claim, tags=[], actor_id=self.user.id),
            "memory:update": lambda ctx: self.update(memory_id, {"value": "x"}, ctx=ctx),
            "memory:delete": lambda ctx: self.service.revoke_memory(ctx, memory_id, actor_id=self.user.id),
        }
        for scope, call in calls.items():
            with self.subTest(scope=scope), self.assertRaises(domain.MissingScope) as caught:
                call(Ctx(self.space.id, ALL_SCOPES - {scope}))
            self.assertEqual(caught.exception.scope, scope)
        with self.assertRaises(domain.MissingScope):
            self.service.supersede(Ctx(self.space.id, frozenset()), memory_id, uuid.uuid4(), actor_id=self.user.id)


class CreateManualTests(DomainTestCase):
    def create(self, value="tea", tags=(), **claim):
        claim = CandidateClaim(**{"kind": "fact", "subject": "user", "predicate": "likes", "value": value, **claim})
        return self.service.create_manual(self.ctx, claim, tags=list(tags), actor_id=self.user.id)

    def test_uses_the_one_write_path(self):
        memory = CanonicalMemory.objects.get(id=self.create(tags=["drinks"]))
        self.assertEqual((memory.tags, memory.verification_status, memory.version), (["drinks"], "user_confirmed", 1))
        self.assertEqual(memory.evidence.get().provider, "manual")
        job = ImportJob.objects.get()
        self.assertEqual((job.method, job.state, job.counts["applied"]), ("manual", "completed", 1))
        self.assertEqual(job.candidates.get().committed_memory, memory)
        self.assertEqual(self.events(), ["job.created", "memory.created", "memory.approved"])

    def test_known_claim_returns_the_existing_memory(self):
        self.assertEqual(self.create(), self.create("TEA"))
        self.assertEqual(ImportJob.objects.latest("created_at").counts["skipped"], 1)

    def test_invalid_claim_leaves_nothing_behind(self):
        for name, bad in (("kind", "mood"), ("subject", " "), ("value", "x" * 4001), ("language", "x" * 9)):
            with self.subTest(name=name), self.assertRaises(domain.InvalidClaim) as caught:
                self.create(**{name: bad})
            self.assertEqual(list(caught.exception.errors), [name])
        with self.assertRaises(domain.InvalidClaim):
            self.create(tags=[1])
        self.assertFalse(ImportJob.objects.exists())


class UpdateRevokeSupersedeTests(DomainTestCase):
    def setUp(self):
        super().setUp()
        self.memory_id = self.approve(make_candidate(self.space, claim_type="inferred")).memory_id
        MemoryEvent.objects.all().delete()

    def stored(self):
        return CanonicalMemory.objects.get(id=self.memory_id)

    def test_update_bumps_the_version_and_refuses_a_stale_one(self):
        self.update(self.memory_id, {"value": "sencha", "tags": ["tea"]})
        memory = self.stored()
        self.assertEqual((memory.value, memory.version, memory.verification_status), ("sencha", 2, "user_confirmed"))
        self.assertEqual(memory.content_hash, claim_hash("preference", "user", "drinks", "sencha"))
        with self.assertRaises(domain.VersionConflict) as caught:
            self.update(self.memory_id, {"value": "stale"}, version=1)
        self.assertEqual(caught.exception.current_version, 2)
        self.assertEqual(self.stored().value, "sencha")
        event = MemoryEvent.objects.get()
        self.assertEqual(
            event.payload,
            {"memory_id": str(self.memory_id), "fields": ["tags", "value"], "from_version": 1, "to_version": 2},
        )

    def test_tag_edit_does_not_confirm_the_claim(self):
        self.assertEqual(self.update(self.memory_id, {"tags": ["tea"]}).verification_status, "inferred")

    def test_unchanged_update_is_not_a_new_version(self):
        self.assertEqual(self.update(self.memory_id, {"value": "oolong"}).version, 1)
        self.assertEqual(self.events(), [])

    def test_invalid_updates_are_refused(self):
        now = timezone.now()
        for changes in (
            {"sensitivity": "normal"}, {"status": "active"}, {"value": ""}, {"valid_from": "2026-01-01"},
            {"valid_from": now, "valid_until": now - timedelta(days=1)},
        ):
            with self.subTest(changes=list(changes)), self.assertRaises(domain.InvalidClaim):
                self.update(self.memory_id, changes)
        self.assertEqual(self.stored().version, 1)

    def test_update_into_an_existing_claim_is_a_duplicate(self):
        other = self.approve(make_candidate(self.space, "sencha")).memory_id
        with self.assertRaises(domain.DuplicateActiveClaim) as caught:
            self.update(self.memory_id, {"value": "Sencha"})
        self.assertEqual(caught.exception.existing_memory_id, other)
        self.assertEqual(self.stored().value, "oolong")

    def test_revoke_is_immediate_and_repeatable(self):
        for _ in range(2):
            self.service.revoke_memory(self.ctx, self.memory_id, actor_id=self.user.id)
        self.assertEqual(self.stored().status, "revoked")
        self.assertEqual(self.events(), ["memory.revoked"])
        with self.assertRaises(domain.NotInScope):
            self.update(self.memory_id, {"value": "x"})

    def test_supersede_links_old_to_new(self):
        new_id = self.approve(make_candidate(self.space, "sencha")).memory_id
        MemoryEvent.objects.all().delete()
        for _ in range(2):
            self.service.supersede(self.ctx, self.memory_id, new_id, actor_id=self.user.id)
        old = self.stored()
        self.assertEqual((old.status, old.superseded_by_id), ("superseded", new_id))
        self.assertEqual(self.events(), ["memory.superseded"])
        for pair in ((new_id, new_id), (new_id, self.memory_id)):
            with self.assertRaises(domain.InvalidMemoryState):
                self.service.supersede(self.ctx, *pair, actor_id=self.user.id)
        with self.assertRaises(domain.InvalidMemoryState):
            self.update(self.memory_id, {"value": "x"})


@skipUnless(connection.vendor == "postgresql", "needs row locks: run on Postgres")
class ConcurrentWriteTests(TransactionTestCase):
    def race(self, *calls):
        barrier, results = threading.Barrier(len(calls)), []

        def run(call):
            try:
                barrier.wait(timeout=10)
                results.append(call())
            except Exception as error:
                results.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=(call,)) for call in calls]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(len(results), len(calls))
        return results

    def test_same_claim_approved_twice_at_once_is_stored_once(self):
        user, space = make_space("a@example.test")
        service, ctx = MemoryDomainService(), Ctx(space.id)
        candidates = [make_candidate(space) for _ in range(4)]
        results = self.race(*[
            lambda c=c: service.approve_candidate(ctx, c.id, actor_id=user.id) for c in candidates
        ])
        self.assertEqual(sorted(r.outcome for r in results), ["applied", "skipped", "skipped", "skipped"])
        self.assertEqual(len({r.memory_id for r in results}), 1)
        self.assertEqual(CanonicalMemory.objects.count(), 1)

    def test_only_one_of_two_edits_of_a_version_wins(self):
        user, space = make_space("a@example.test")
        service, ctx = MemoryDomainService(), Ctx(space.id)
        memory_id = service.approve_candidate(ctx, make_candidate(space).id, actor_id=user.id).memory_id
        results = self.race(*[
            lambda v=v: service.update_memory(
                ctx, memory_id, changes={"value": v}, expected_version=1, actor_id=user.id
            )
            for v in ("sencha", "assam")
        ])
        self.assertEqual(sum(isinstance(r, domain.VersionConflict) for r in results), 1)
        self.assertEqual(CanonicalMemory.objects.get().version, 2)
