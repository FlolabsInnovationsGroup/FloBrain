"""S1.3 PR 2b: ``process_import_job`` and the AI-service client.

Owner seat: M3. The AI service is always faked: no test sends anything over the network.
Invented people and text only.
"""
import io
import json
import urllib.error
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryCategory, MemoryEvent, MemorySpace
from universal_memory.services import ai_service, authz, ingestion
from universal_memory.services.ai_service import AIServiceError
from universal_memory.services.domain import MemoryDomainService
from universal_memory.tasks.imports import run_import
from users.jwt_utils import make_access_token
from users.models import User

TEXT = "I prefer Python. My sister lives in Lagos."
MARKER = "ZZ-SUBMITTED-TEXT-MARKER-7f3a"


def draft(quote, *, record_id="RID", kind="preference", subject="user", predicate="prefers", value="Python",
          **changes):
    start = TEXT.find(quote)
    return {
        "kind": kind, "subject": subject, "predicate": predicate, "value": value, "language": "en",
        "claim_type": "explicit", "confidence": 0.9, "tags": [], "requires_review": True,
        "recommended_action": "add", "dedup_key": "x", "space": "work", "space_is_new": False,
        "evidence": [{"record_id": record_id, "message_id": "1",
                      "span_start": start, "span_end": start + len(quote), "quote": quote}],
        **changes,
    }


class WorkerTestCase(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna)

    def make_job(self, ctx=None, text=TEXT, **policy):
        ctx = ctx or self.ctx
        data = {"method": "paste", "content": text, "source_provider": "other", "policy": policy}
        return ingestion.create_import_job(ctx, data)[0], ctx

    def run_with(self, job, ctx, answer=None, error=None):
        """Run the task with a fake ``extract``; ``answer`` may use ``RID`` for the record id."""
        def fake(records, *, policy, spaces=None):
            if error:
                raise error
            rid = records[0].record_id
            body = json.loads(json.dumps(answer or {"drafts": []}).replace('"RID"', json.dumps(rid)))
            return body
        with mock.patch.object(ai_service, "extract", side_effect=fake) as called:
            run_import(str(job.id), authz.job_payload(ctx))
        job.refresh_from_db()
        return called


class ProcessImportJobTests(WorkerTestCase):
    def test_paste_becomes_candidates_waiting_for_review(self):
        job, ctx = self.make_job()
        called = self.run_with(job, ctx, {"drafts": [draft("I prefer Python", record_id="RID")]})
        self.assertEqual(job.state, "review_required")
        self.assertEqual(job.counts["candidates"], 1)
        self.assertIsNotNone(job.started_at)
        candidate = MemoryCandidate.objects.get(import_job=job)
        self.assertEqual((candidate.space_id, candidate.status, candidate.value), (job.space_id, "pending", "Python"))
        self.assertTrue(candidate.requires_review)
        self.assertEqual(candidate.evidence[0]["conversation_id"], f"paste:{job.id}")
        sent_records = called.call_args.args[0]
        self.assertEqual(sent_records[0].messages[0].text, TEXT)
        spaces = called.call_args.kwargs["spaces"]
        self.assertCountEqual([item["key"] for item in spaces],
                         ["About me", "Academics", "Work", "Home", "Health", "Money", "Other"])
        moves = list(MemoryEvent.objects.filter(import_job=job, event_type="job.state_changed")
                     .order_by("id").values_list("payload__to", flat=True))
        self.assertEqual(moves, ["validating", "parsing", "extracting", "reconciling", "review_required"])

    def test_model_output_is_checked_against_the_source(self):
        job, ctx = self.make_job()
        drafts = [
            draft("I prefer Python", record_id="RID"),
            draft("I prefer Python", record_id="RID") | {"evidence": [{
                "record_id": "RID", "message_id": "1", "span_start": 0, "span_end": 5, "quote": "wrong"}]},
            draft("I prefer Python", record_id="RID", kind="secret_kind"),
            draft("I prefer Python", record_id="another-record"),
            draft("My sister lives in Lagos", record_id="RID", kind="relationship", subject="sister",
                  predicate="lives in", value="Lagos", confidence=7),
        ]
        self.run_with(job, ctx, {"drafts": drafts})
        self.assertEqual(MemoryCandidate.objects.filter(import_job=job).count(), 1)
        event = MemoryEvent.objects.get(import_job=job, event_type="candidates.persisted")
        self.assertEqual((event.payload["count"], event.payload["failed_count"]), (1, 4))

    def test_the_same_claim_twice_is_one_candidate_with_both_quotes(self):
        job, ctx = self.make_job()
        twice = [draft("I prefer Python", record_id="RID"), draft("Python", record_id="RID")]
        self.run_with(job, ctx, {"drafts": twice})
        candidate = MemoryCandidate.objects.get(import_job=job)
        self.assertEqual([item["quote"] for item in candidate.evidence], ["I prefer Python", "Python"])

    def test_nothing_is_sent_when_the_policy_or_sensitivity_forbids_it(self):
        job, ctx = self.make_job(allow_external_extraction=False)
        self.assertFalse(self.run_with(job, ctx).called)
        self.assertEqual((job.state, job.error["code"]), ("failed", "external_extraction_disabled"))
        MemorySpace.objects.filter(id=self.ctx.space_id).update(default_sensitivity="private_only")
        job, ctx = self.make_job()
        self.assertFalse(self.run_with(job, ctx).called)
        self.assertEqual(job.error["code"], "private_only")

    def test_a_removed_member_sends_nothing(self):
        team = Team.objects.create(name="Red", created_by=self.anna)
        member = TeamMember.objects.create(team=team, user=self.anna, role="lead")
        job, ctx = self.make_job(authz.resolve_org_space(self.anna, team.id))
        member.delete()
        self.assertFalse(self.run_with(job, ctx).called)
        self.assertEqual((job.state, job.error["code"]), ("failed", "access_revoked"))

    def test_a_cancelled_job_is_left_alone(self):
        job, ctx = self.make_job()
        ingestion.cancel_job(ctx, job.id)
        self.assertFalse(self.run_with(job, ctx).called)
        self.assertEqual(job.state, "cancelled")

    def test_service_errors_fail_the_job_without_its_text(self):
        job, ctx = self.make_job(text=f"{MARKER} hello")
        self.run_with(job, ctx, error=AIServiceError("model_unavailable", retryable=True))
        self.assertEqual((job.state, job.error["code"], job.error["retryable"]), ("failed", "extraction_unavailable", True))
        self.assertEqual(job.input_text, "")  # ADR-007
        texts = [str(job.error)] + [str(p) for p in MemoryEvent.objects.values_list("payload", flat=True)]
        self.assertFalse(any(MARKER in text for text in texts))
        ingestion.retry_job(ctx, job.id)  # the text is gone, so the second run stops cleanly
        job.refresh_from_db()
        self.assertFalse(self.run_with(job, ctx).called)
        self.assertEqual(job.error["code"], "input_gone")

    def test_failed_parts_are_still_reviewed_or_fail_the_job(self):
        """S1.5 rule of 2026-12-31: what was found is reviewed; the failures are counted."""
        job, ctx = self.make_job()
        gone = [{"conversation_id": "RID", "error": "unavailable", "retryable": True}]
        self.run_with(job, ctx, {"drafts": [draft("I prefer Python", record_id="RID")], "failed": gone})
        self.assertEqual((job.state, job.counts["candidates"], job.progress["failed"]), ("review_required", 1, 1))
        job, ctx = self.make_job()
        self.run_with(job, ctx, {"drafts": [], "failed": gone})
        self.assertEqual((job.state, job.error["code"]), ("failed", "extraction_unavailable"))


class SuggestedSpaceTests(WorkerTestCase):
    """M4 suggests an area of life; M1's columns keep it; M1's approval files the memory (S1.5 uses this)."""

    def saved(self, **changes):
        job, ctx = self.make_job()
        self.run_with(job, ctx, {"drafts": [draft("I prefer Python", **changes)]})
        return MemoryCandidate.objects.get(import_job=job), ctx

    def test_known_space_new_space_and_bad_names(self):
        cases = [
            ({"space": "Work", "space_is_new": False}, ("Work", False)),
            ({"space": "  drone   racing ", "space_is_new": True}, ("drone racing", True)),
            ({"space": "x" * 65, "space_is_new": True}, ("", False)),
            ({"space": 7, "space_is_new": True}, ("", False)),
            ({"space": "Work", "space_is_new": "yes"}, ("Work", False)),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                candidate, _ = self.saved(**changes)
                self.assertEqual((candidate.category, candidate.space_is_new), expected)

    def test_tags_are_kept_clean_and_capped(self):
        candidate, _ = self.saved(tags=["tea", " tea ", "", 5, "t" * 65] + [f"t{n}" for n in range(30)])
        self.assertEqual(candidate.tags[:2], ["tea", "t0"])
        self.assertEqual(len(candidate.tags), 20)

    def test_a_team_without_spaces_sends_an_empty_list(self):
        team = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=team, user=self.anna, role="lead")
        job, ctx = self.make_job(authz.resolve_org_space(self.anna, team.id))
        self.assertEqual(self.run_with(job, ctx).call_args.kwargs["spaces"], [])

    def test_approval_files_the_memory_and_creates_a_new_space_only_then(self):
        service = MemoryDomainService()
        known, ctx = self.saved(space="Work")
        memory = CanonicalMemory.objects.get(id=service.approve_candidate(ctx, known.id, actor_id=self.anna.id).memory_id)
        self.assertEqual(memory.category.name, "Work")
        new, ctx = self.saved(space="drone_racing", space_is_new=True, value="Rust", predicate="also prefers")
        self.assertFalse(MemoryCategory.objects.filter(space_id=ctx.space_id, name="drone_racing").exists())
        memory = CanonicalMemory.objects.get(id=service.approve_candidate(ctx, new.id, actor_id=self.anna.id).memory_id)
        self.assertEqual(memory.category.name, "drone_racing")


@override_settings(ROOT_URLCONF="universal_memory.urls_testing")
class DispatchTests(WorkerTestCase):
    def test_a_new_job_is_queued_after_commit_with_ids_only(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.anna.id))}")
        with mock.patch("universal_memory.tasks.imports.process_import_job.delay") as delay:
            with self.captureOnCommitCallbacks(execute=True):
                response = client.post("/api/v2/me/memory/imports/", {"method": "paste", "content": TEXT}, format="json")
        job_id, payload = delay.call_args.args
        self.assertEqual(job_id, response.data["id"])
        self.assertEqual(payload["space_id"], str(self.ctx.space_id))
        self.assertNotIn("scopes", payload)
        self.assertNotIn(TEXT, json.dumps(payload))


SERVICE = {"MULTIMODAL_SERVICE_URL": "https://ai.example.test", "MULTIMODAL_API_KEY": "k" * 40,
           "MULTIMODAL_ALLOW_HTTP": False, "UM_EXTRACTION_TIMEOUT_S": 900}


def _record():
    job = ImportJob(id="00000000-0000-0000-0000-000000000001", input_text=TEXT, source_provider="other")
    return ingestion.normalize_paste(job)


def _http_error(status, body):
    return urllib.error.HTTPError("https://ai.example.test", status, "x", {}, io.BytesIO(json.dumps(body).encode()))


@override_settings(**SERVICE)
class AIServiceClientTests(SimpleTestCase):
    def test_request_shape(self):
        with mock.patch.object(ai_service, "_post", return_value={"drafts": []}) as post:
            ai_service.extract([_record()], policy={"allow_external_extraction": True})
        url, body, headers, timeout = post.call_args.args
        body = json.loads(body)
        self.assertEqual((url, timeout), ("https://ai.example.test/memory/extract", 900))
        self.assertEqual(headers["Authorization"], "Bearer " + "k" * 40)
        self.assertEqual(body["records"][0]["messages"], [{"message_id": "1", "role": "user", "text": TEXT}])
        self.assertNotIn("spaces", body)

    @override_settings(MULTIMODAL_SERVICE_URL="http://203.0.113.5:8000")
    def test_plain_http_to_a_public_address_is_refused(self):
        with mock.patch.object(ai_service, "_post") as post, self.assertRaises(AIServiceError) as caught:
            ai_service.extract([_record()], policy={"allow_external_extraction": True})
        self.assertFalse(post.called)
        self.assertEqual((caught.exception.code, caught.exception.retryable), ("insecure_transport", False))

    @override_settings(MULTIMODAL_API_KEY="")
    def test_missing_key_is_not_configured(self):
        with self.assertRaises(AIServiceError) as caught:
            ai_service.extract([_record()], policy={"allow_external_extraction": True})
        self.assertEqual(caught.exception.code, "not_configured")

    def test_errors_map_to_fixed_codes(self):
        cases = [
            (_http_error(503, {"detail": MARKER, "code": "model_unavailable", "retryable": True}), "model_unavailable", True),
            (_http_error(401, {"detail": "bad key"}), "not_configured", False),
            (_http_error(422, {"detail": MARKER, "code": "invalid_request"}), "invalid_request", False),
            (_http_error(500, {"detail": MARKER, "code": MARKER}), "unavailable", True),
            (urllib.error.URLError("down"), "unavailable", True),
            (TimeoutError(), "unavailable", True),
            (ValueError("not json"), "invalid_output", False),
        ]
        for raised, code, retryable in cases:
            with self.subTest(code=code), mock.patch.object(ai_service, "_post", side_effect=raised):
                with self.assertRaises(AIServiceError) as caught:
                    ai_service.extract([_record()], policy={"allow_external_extraction": True})
                self.assertEqual((caught.exception.code, caught.exception.retryable), (code, retryable))
                self.assertNotIn(MARKER, str(caught.exception))
