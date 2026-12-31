"""Universal Memory tests for S2.3

Owner seat: M3. Roadmap task(s): S2.3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from unittest import mock

from django.test import TestCase, override_settings

from universal_memory.adapters.base import Checkpoint, NormalizedMessage, NormalizedRecord
from universal_memory.models import ImportJob, MemoryCandidate, MemoryEvent
from universal_memory.services import ai_service, authz, batches, ingestion, review
from universal_memory.tasks import imports
from users.models import User

ARCHIVE = ImportJob.Method.ARCHIVE_UPLOAD


def text(n):
    return f"I like colour {n}."


def conversation(n, *, empty=False):
    message = NormalizedMessage("1", "user", "" if empty else text(n), None, None, {})
    return NormalizedRecord(f"c{n}", "chatgpt", "", None, None, (message,), f"conversations/{n}", ())


class ListSource:
    """Stands in for an adapter over a validated archive (04-INTERFACES.md section 6): stable order, and a
    checkpoint never yields a record before it again."""

    def __init__(self, records):
        self.records = records

    def enumerate(self, checkpoint):
        start = checkpoint.position if checkpoint else 0
        for position, record in enumerate(self.records[start:], start + 1):
            yield record, Checkpoint(record.record_id, position)


def draft(record):
    quote = record.messages[0].text
    return {"kind": "preference", "subject": "user", "predicate": "likes", "value": quote[7:-1], "language": "en",
            "claim_type": "explicit", "confidence": 0.9, "tags": [], "requires_review": True,
            "recommended_action": "add", "dedup_key": "x", "space": "Other", "space_is_new": False,
            "evidence": [{"record_id": record.record_id, "message_id": "1", "span_start": 0,
                          "span_end": len(quote), "quote": quote}]}


class FakeAI:
    """``extract`` per batch: ``crash`` raises like a dying worker, ``fail`` names records M4 could not read,
    ``down`` makes the whole call fail."""

    def __init__(self, crash=(), fail=(), down=False):
        self.crash, self.fail, self.down, self.batches = set(crash), set(fail), down, []

    def __call__(self, records, *, policy, spaces=None):
        ids = [record.record_id for record in records]
        self.batches.append(ids)
        if self.crash & set(ids):
            self.crash.clear()
            raise RuntimeError("worker died")
        if self.down:
            raise ai_service.AIServiceError("unavailable", retryable=True)
        return {"drafts": [draft(r) for r in records if r.record_id not in self.fail],
                "failed": [{"conversation_id": i, "error": "unavailable", "retryable": True}
                           for i in ids if i in self.fail]}


@override_settings(UM_IMPORT_BATCH_SIZE=3)
class BatchCase(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna)
        self.records = [conversation(n) for n in range(1, 11)]
        batches.register_source(ARCHIVE, lambda job: ListSource(self.records))
        self.addCleanup(batches._SOURCES.pop, ARCHIVE, None)

    def make_job(self):
        job, _ = ingestion.create_import_job(self.ctx, {"method": "paste", "content": "x", "source_provider": "other"})
        ImportJob.objects.filter(id=job.id).update(method=ARCHIVE, input_text="")
        return job

    def import_with(self, job, ai):
        with mock.patch.object(ai_service, "extract", ai):
            return imports.run_import(str(job.id), authz.job_payload(self.ctx))

    def job(self, job):
        return ImportJob.objects.get(id=job.id)


class S23BatchProcessingTests(BatchCase):
    def test_failed_batch_resumes_from_checkpoint(self):
        """S2.3: A failed batch does not require restarting the entire archive."""
        job, ai = self.make_job(), FakeAI(crash={"c7"})
        with self.assertRaises(RuntimeError):
            self.import_with(job, ai)
        stopped = self.job(job)
        self.assertEqual((stopped.state, stopped.progress["checkpoint"]),
                         ("extracting", {"last_record_id": "c6", "position": 6}))
        self.import_with(job, ai)  # the broker hands the task out again
        self.assertEqual(ai.batches, [["c1", "c2", "c3"], ["c4", "c5", "c6"], ["c7", "c8", "c9"],
                                      ["c7", "c8", "c9"], ["c10"]])
        self.assertEqual(self.job(job).state, "review_required")

    def test_retry_does_not_duplicate_records(self):
        """S2.3: Successfully processed records are not duplicated on retry."""
        job, ai = self.make_job(), FakeAI(fail={"c4", "c9"})
        self.import_with(job, ai)
        self.assertEqual(MemoryCandidate.objects.filter(import_job=job).count(), 8)
        for candidate in MemoryCandidate.objects.filter(import_job=job):
            review.decide(self.ctx, candidate.id, "skip", actor_id=self.anna.id)
        self.assertEqual(self.job(job).state, "partially_completed")
        ingestion.retry_job(self.ctx, job.id)
        again = FakeAI()
        self.import_with(job, again)
        self.assertEqual(again.batches, [["c4", "c9"]])  # only what failed, nothing before it
        values = list(MemoryCandidate.objects.filter(import_job=job).values_list("dedup_key", flat=True))
        self.assertEqual((len(values), len(set(values))), (10, 10))
        done = self.job(job)
        self.assertEqual((done.progress["failed"], done.progress["succeeded"], done.progress["failed_records"]),
                         (0, 10, []))
        self.assertNotIn("retry", done.progress)

    def test_progress_counters_accurate(self):
        """S2.3: Job progress is accurate."""
        self.records[4] = conversation(5, empty=True)  # nothing to read: skipped
        job, ai = self.make_job(), FakeAI(fail={"c2"})
        seen = []
        real_save = batches.save_batch

        def watch(*args, **kwargs):
            progress = real_save(*args, **kwargs)
            seen.append((progress["processed"], progress["checkpoint"]["position"]))
            return progress

        with mock.patch.object(batches, "save_batch", watch):
            self.import_with(job, ai)
        self.assertEqual(seen, [(3, 3), (6, 6), (9, 9), (10, 10)])
        progress = self.job(job).progress
        self.assertEqual({name: progress[name] for name in ("total", "processed", "succeeded", "skipped", "failed")},
                         {"total": 10, "processed": 10, "succeeded": 8, "skipped": 1, "failed": 1})
        self.assertEqual(self.job(job).counts["candidates"], 8)

    def test_partial_import_reported(self):
        """S2.3: Partial imports are reported explicitly."""
        job = self.make_job()
        self.import_with(job, FakeAI(fail={"c3"}))
        reviewed = self.job(job)
        self.assertEqual((reviewed.state, reviewed.progress["failed_records"]), ("review_required", ["c3"]))
        event = MemoryEvent.objects.filter(import_job=reviewed, payload__to="reconciling").get()
        self.assertEqual(event.payload["reason_code"], "some_parts_failed")
        for candidate in MemoryCandidate.objects.filter(import_job=job):
            review.decide(self.ctx, candidate.id, "skip", actor_id=self.anna.id)
        self.assertEqual(self.job(job).state, "partially_completed")


class S23BatchRulesTests(BatchCase):
    """M3's own rules around the four skeletons."""

    def test_one_batch_per_task_run(self):
        job, ai = self.make_job(), FakeAI()
        payload = authz.job_payload(self.ctx)
        with mock.patch.object(ai_service, "extract", ai):
            results = [imports.run_import(str(job.id), payload, one_batch=True) for _ in range(5)]
        self.assertEqual(results, [True, True, True, False, False])
        self.assertEqual(len(ai.batches), 4)

    def test_a_cancel_stops_the_next_batch_and_a_late_batch_is_dropped(self):
        job, ai = self.make_job(), FakeAI()
        payload = authz.job_payload(self.ctx)
        with mock.patch.object(ai_service, "extract", ai):
            imports.run_import(str(job.id), payload, one_batch=True)
            seen = self.job(job).progress
            ingestion.cancel_job(self.ctx, job.id)
            self.assertFalse(imports.run_import(str(job.id), payload, one_batch=True))
        late = batches.save_batch(job.id, seen, [(self.records[3], Checkpoint("c4", 4))], {"drafts": []})
        self.assertIsNone(late)
        self.assertEqual(len(ai.batches), 1)

    def test_the_same_batch_saved_twice_counts_once(self):
        job, ai = self.make_job(), FakeAI()
        payload = authz.job_payload(self.ctx)
        with mock.patch.object(ai_service, "extract", ai):
            imports.run_import(str(job.id), payload, one_batch=True)
        seen = self.job(job).progress
        batch = [(record, Checkpoint(record.record_id, n)) for n, record in enumerate(self.records[3:6], 4)]
        self.assertIsNotNone(batches.save_batch(job.id, seen, batch, ai(self.records[3:6], policy={})))
        self.assertIsNone(batches.save_batch(job.id, seen, batch, ai(self.records[3:6], policy={})))
        self.assertEqual(self.job(job).progress["processed"], 6)

    def test_ai_down_fails_every_record_and_the_job_as_retryable(self):
        job = self.make_job()
        self.import_with(job, FakeAI(down=True))
        failed = self.job(job)
        self.assertEqual((failed.state, failed.error["code"], failed.error["retryable"]),
                         ("failed", "extraction_unavailable", True))
        self.assertEqual(len(failed.progress["failed_records"]), 10)

    def test_a_failure_m4_does_not_name_fails_the_whole_batch(self):
        job = self.make_job()

        def unnamed(records, *, policy, spaces=None):
            return {"drafts": [draft(r) for r in records], "failed": [{"error": "unavailable", "retryable": True}]}

        with override_settings(UM_IMPORT_BATCH_SIZE=10):
            self.import_with(job, unnamed)
        self.assertEqual(self.job(job).progress["failed"], 10)

    def test_no_reader_for_archives_yet_fails_clearly(self):
        batches._SOURCES.pop(ARCHIVE)
        job = self.make_job()
        self.import_with(job, FakeAI())
        self.assertEqual(self.job(job).error["code"], "archive_unavailable")

    def test_the_task_queues_the_next_batch_and_gives_up_as_retryable(self):
        job, payload = self.make_job(), authz.job_payload(self.ctx)
        task = imports.process_import_job
        with mock.patch.object(ai_service, "extract", FakeAI()), mock.patch.object(task, "delay") as queued:
            task.run(str(job.id), payload)
        queued.assert_called_once_with(str(job.id), payload)
        with mock.patch.object(ai_service, "extract", FakeAI(crash={"c4"})), \
                mock.patch.object(task, "max_retries", 0), self.assertRaises(RuntimeError):
            task.run(str(job.id), payload)
        failed = self.job(job)
        self.assertEqual((failed.state, failed.error["code"], failed.progress["checkpoint"]["position"]),
                         ("failed", "extraction_unavailable", 3))


class StalledImportTests(BatchCase):
    """The 5-minute check: an import whose worker died is queued again (real worker test, 2026-12-31)."""

    def age(self, job, minutes):
        from datetime import timedelta

        from django.utils import timezone

        ImportJob.objects.filter(id=job.id).update(updated_at=timezone.now() - timedelta(minutes=minutes))

    def test_a_stalled_import_is_queued_once_and_resumes_at_its_checkpoint(self):
        job, ai = self.make_job(), FakeAI(crash={"c7"})
        with self.assertRaises(RuntimeError):
            self.import_with(job, ai)
        self.age(job, 21)
        with mock.patch.object(imports.process_import_job, "delay") as queued:
            self.assertEqual(imports.resume_stalled(), 1)
            self.assertEqual(imports.resume_stalled(), 0)  # claimed: the next sweep leaves it alone
        (job_id, payload), _ = queued.call_args
        self.assertEqual(job_id, str(job.id))
        with mock.patch.object(ai_service, "extract", ai):
            imports.run_import(job_id, payload)  # what the queued task does
        self.assertEqual(ai.batches[-2:], [["c7", "c8", "c9"], ["c10"]])
        self.assertEqual(self.job(job).state, "review_required")

    def test_busy_finished_and_waiting_imports_are_left_alone(self):
        busy, ai = self.make_job(), FakeAI(crash={"c4"})
        with self.assertRaises(RuntimeError):
            self.import_with(busy, ai)
        self.age(busy, 19)  # under UM_IMPORT_STALL_MINUTES: maybe a slow AI call
        done = self.make_job()
        self.import_with(done, FakeAI())
        self.age(done, 60)  # review_required: waits for the owner, not for a worker
        with mock.patch.object(imports.process_import_job, "delay") as queued:
            self.assertEqual(imports.resume_stalled(), 0)
        queued.assert_not_called()

    def test_a_team_import_is_queued_with_its_team(self):
        from teams.models import Team, TeamMember

        red = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=red, user=self.anna, role="lead")
        self.ctx = authz.resolve_org_space(self.anna, red.id)
        job = self.make_job()
        self.age(job, 30)  # queued, never started: its first message was lost
        with mock.patch.object(imports.process_import_job, "delay") as queued:
            imports.resume_stalled()
        (_, payload), _ = queued.call_args
        self.assertEqual(payload, authz.job_payload(self.ctx) | {"request_id": ""})
        with mock.patch.object(ai_service, "extract", FakeAI()):
            imports.run_import(str(job.id), payload)
        self.assertEqual(self.job(job).state, "review_required")
