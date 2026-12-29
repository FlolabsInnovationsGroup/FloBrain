"""Universal Memory tests for S1.1

Owner seat: M1. Roadmap task(s): S1.1.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase

from teams.models import Team
from universal_memory.events.emit import record_event
from universal_memory.models import (
    CanonicalMemory,
    ImportJob,
    MemoryCandidate,
    MemoryCategory,
    MemoryEvent,
    MemorySpace,
    ProcessingPolicy,
    SourceEvidence,
    claim_hash,
)
from universal_memory.policies.defaults import DEFAULT_POLICY, policy_snapshot
from users.models import User

CLAIM = {"kind": "preference", "subject": "user", "predicate": "prefers", "value": "synthetic oolong-7731"}


class S11ModelsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="a@example.test")
        self.team = Team.objects.create(name="Synthetic", created_by=User.objects.create(email="lead@example.test"))
        self.personal = MemorySpace.objects.create(kind="personal", owner_user=self.user)
        self.org = MemorySpace.objects.create(kind="organization", owner_team=self.team)

    def make_job(self, space=None, **fields):
        fields = {"method": "paste", "source_provider": "other", "created_by": self.user, **fields}
        return ImportJob.objects.create(space=space or self.personal, **fields)

    def make_memory(self, space=None, **fields):
        fields = {**CLAIM, "content_hash": claim_hash(**CLAIM), **fields}
        return CanonicalMemory.objects.create(space=space or self.personal, **fields)

    def assertRefused(self, create, **fields):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create(**fields)

    def test_models_represent_canonical_structure(self):
        """S1.1: The models can represent the approved canonical memory structure."""
        job = self.make_job()
        memory = self.make_memory(import_job=job, created_by=self.user)
        memory.full_clean()
        memory.refresh_from_db()
        self.assertEqual(
            (memory.status, memory.sensitivity, memory.verification_status, memory.version, memory.tags),
            ("active", "normal", "unverified", 1, []),
        )
        # ADR-017: personal unless the backend says otherwise.
        self.assertEqual((memory.data_class, memory.category, memory.proposed_by_buddy), (2, None, None))
        self.assertEqual((job.state, job.attempt, job.max_attempts), ("created", 1, 3))
        for field, bad in (("kind", "mood"), ("data_class", 4), ("confidence", 1.5), ("status", "gone")):
            with self.subTest(field=field), self.assertRaises(ValidationError) as caught:
                CanonicalMemory(space=self.org, **{**CLAIM, "content_hash": "x", field: bad}).full_clean()
            self.assertEqual(list(caught.exception.error_dict), [field])
        self.assertEqual(policy_snapshot(), DEFAULT_POLICY)
        self.assertEqual(policy_snapshot(ProcessingPolicy(name="unsaved")), DEFAULT_POLICY)

    def test_personal_and_org_records_separated(self):
        """S1.1: Personal and organization records remain separated."""
        mine = self.make_memory()
        theirs = self.make_memory(self.org)  # the same claim may exist once in each space
        self.assertEqual(list(self.personal.memories.all()), [mine])
        self.assertEqual(list(self.org.memories.all()), [theirs])

        org_job = self.make_job(self.org)
        org_policy = ProcessingPolicy.objects.create(space=self.org, name="strict")
        with self.assertRaises(ValidationError):
            self.make_memory(value="other", content_hash="1", import_job=org_job)
        with self.assertRaises(ValidationError):
            self.make_job(policy=org_policy)
        with self.assertRaises(ValidationError):
            MemoryCandidate.objects.create(
                space=self.personal, import_job=org_job, claim_type="explicit", confidence=1, dedup_key="1", **CLAIM
            )
        # A global default policy fits every space.
        self.make_job(policy=ProcessingPolicy.objects.create(name="default"))

    def test_invalid_ownership_rejected(self):
        """S1.1: Invalid ownership relationships cannot be created through normal application writes."""
        other = User.objects.create(email="b@example.test")
        create = MemorySpace.objects.create
        self.assertRefused(create, kind="personal")
        self.assertRefused(create, kind="personal", owner_team=self.team)
        self.assertRefused(create, kind="personal", owner_user=other, owner_team=self.team)
        self.assertRefused(create, kind="organization", owner_user=other)
        self.assertRefused(create, kind="personal", owner_user=self.user)  # a second personal space
        self.assertRefused(create, kind="organization", owner_team=self.team)
        self.assertRefused(create, kind="room", owner_user=other)  # reserved until ADR-021
        self.assertEqual(MemorySpace.objects.count(), 2)

    def test_existing_migrations_still_apply(self):
        """S1.1: Existing application migrations continue to work."""
        executor = MigrationExecutor(connection)
        graph = executor.loader.graph
        self.assertEqual(executor.migration_plan(graph.leaf_nodes()), [])
        self.assertEqual(executor.loader.detect_conflicts(), {})
        # Additive: 0001 only creates its own tables, and no other app depends on it.
        first = graph.nodes[("universal_memory", "0001_initial")]
        self.assertEqual(
            {type(operation).__name__ for operation in first.operations},
            {"CreateModel", "AddField", "AddConstraint", "AddIndex"},
        )
        dependants = {key[0] for key in graph.backwards_plan(("universal_memory", "0001_initial"))}
        self.assertEqual(dependants, {"universal_memory"})

    def test_crud_relationships_constraints_deletion(self):
        """S1.1: Tests verify creation, updates, relationships, constraints, and deletion behavior."""
        job = self.make_job(idempotency_key="k1")
        memory = self.make_memory(import_job=job)
        evidence = SourceEvidence.objects.create(memory=memory, import_job=job, provider="other", quote="q")
        candidate = MemoryCandidate.objects.create(
            space=self.personal, import_job=job, claim_type="explicit", confidence=1, dedup_key="1", **CLAIM
        )
        event = record_event(self.personal, "memory.created", memory=memory, candidate=candidate, import_job=job)

        self.assertRefused(self.make_memory)  # the same active claim
        self.assertRefused(self.make_job, idempotency_key="k1")
        self.make_job(), self.make_job()  # no key, no conflict
        self.assertRefused(
            MemoryCandidate.objects.create,
            space=self.personal, import_job=job, claim_type="explicit", confidence=1, dedup_key="1", **CLAIM,
        )
        ProcessingPolicy.objects.create(name="default")
        self.assertRefused(ProcessingPolicy.objects.create, name="default")

        memory.status = CanonicalMemory.Status.REVOKED
        memory.save()
        replacement = self.make_memory()  # a revoked claim may be stored again

        job.delete()
        for row in (memory, evidence, event):
            row.refresh_from_db()
            self.assertIsNone(row.import_job)
        self.assertFalse(MemoryCandidate.objects.exists())
        memory.delete()
        self.assertFalse(SourceEvidence.objects.exists())
        event.refresh_from_db()
        self.assertIsNone(event.memory)
        with self.assertRaises(TypeError):
            event.save()

        # Deleting a user takes the personal space with it and leaves the organization's.
        kept = self.make_memory(self.org, created_by=self.user)
        self.user.delete()
        self.assertFalse(CanonicalMemory.objects.filter(id=replacement.id).exists())
        kept.refresh_from_db()
        self.assertIsNone(kept.created_by)

    def test_event_payload_refuses_values(self):
        """S1.1: [08-SECURITY.md section 1] MemoryEvent payloads never carry memory values."""
        for payload in (
            {"value": "x"},
            {"quote": "x"},
            {"content": "x"},
            {"input_text": "x"},
            {"Value": "x"},
            {"changes": [{"after": {"value": "x"}}]},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                record_event(self.personal, "memory.edited", payload=payload)
        with self.assertRaises(ValueError):
            record_event(self.personal, "memory.invented")
        with self.assertRaises(ValueError):
            record_event(self.personal, "memory.created", memory=self.make_memory(self.org))
        self.assertFalse(MemoryEvent.objects.exists())
        # Naming the edited field is fine; its text is not there.
        record_event(self.personal, "memory.edited", payload={"fields": ["value"]})

    def test_team_with_memories_cannot_be_deleted(self):
        """ADR-011: deleting a team never cascades into its memories.

        This also stops the deletion of the account that created the team.
        ``DeleteAccountView`` has to handle that before UM_ENABLED is turned on.
        """
        for owner in (self.team, self.team.created_by):
            with self.subTest(owner=type(owner).__name__), self.assertRaises(ProtectedError):
                owner.delete()
        self.org.delete()
        self.team.created_by.delete()

    def test_admin_never_shows_memory_text(self):
        """[08-SECURITY.md] Staff see ids, states and times, not what users stored."""
        secret = "synthetic-secret-4410"
        claim = {"kind": "fact", "subject": secret, "predicate": secret, "value": secret}
        job = self.make_job(input_text=secret)
        category = MemoryCategory.objects.create(space=self.personal, name=secret, description=secret)
        memory = self.make_memory(**claim, tags=[secret], import_job=job, category=category)
        evidence = SourceEvidence.objects.create(memory=memory, provider="other", quote=secret)
        candidate = MemoryCandidate.objects.create(
            space=self.personal, import_job=job, claim_type="explicit", confidence=1, dedup_key="1",
            evidence=[{"quote": secret}], category=secret, tags=[secret], **claim,
        )
        staff = get_user_model().objects.create_superuser("staff", "staff@example.test", "synthetic-pass")
        self.client.force_login(staff)
        for row in (job, category, memory, evidence, candidate):
            base = f"/admin/universal_memory/{row._meta.model_name}/"
            for url in (base, f"{base}{row.pk}/change/"):
                with self.subTest(url=url):
                    response = self.client.get(url)
                    self.assertContains(response, str(row.pk))
                    self.assertNotContains(response, secret)


class S11MigrationTests(TransactionTestCase):
    def _migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)

    def tearDown(self):
        self._migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    def test_migration_reverses_and_reapplies(self):
        """S1.1: 0001 removes only its own tables when reversed, and applies again."""
        def tables():
            return set(connection.introspection.table_names())

        before = tables()
        own = {name for name in before if name.startswith("um_")}
        later = {name for name in before if name.startswith("rt_")}  # from 0003
        self.assertEqual((len(own), len(later)), (8, 4))
        self._migrate([("universal_memory", None)])
        self.assertEqual(tables(), before - own - later)
        self._migrate([("universal_memory", "0001_initial")])
        self.assertEqual(tables(), before - later)
