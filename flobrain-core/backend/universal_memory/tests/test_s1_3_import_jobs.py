"""Universal Memory tests for S1.3

Owner seat: M3. Roadmap task(s): S1.3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from teams.models import Team, TeamMember
from universal_memory.api.serializers.imports import CreateImportSerializer
from universal_memory.models import CanonicalMemory, ImportJob, MemoryCandidate, MemoryEvent, ProcessingPolicy
from universal_memory.models.memories import claim_hash
from universal_memory.services import authz, jobs
from universal_memory.services.ingestion import fingerprint
from users.jwt_utils import make_access_token
from users.models import User

ME = "/api/v2/me/memory/imports/"
SECRET = "ZZ-SUBMITTED-TEXT-MARKER-7f3a"


def org(team_id):
    return f"/api/v2/orgs/{team_id}/memory/imports/"


@override_settings(ROOT_URLCONF="universal_memory.urls_testing")
class ImportApiTestCase(TestCase):
    """Invented people: Anna (lead of Red), Dora (intern of Red), Eve (no team)."""

    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.dora = User.objects.create(email="dora@example.test")
        self.eve = User.objects.create(email="eve@example.test")
        self.red = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=self.red, user=self.anna, role="lead")
        TeamMember.objects.create(team=self.red, user=self.dora, role="intern")

    def client_for(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
        return client

    def submit(self, user, body=None, url=ME, key=None):
        body = body if body is not None else {"method": "paste", "content": "I drink oolong tea."}
        headers = {"HTTP_IDEMPOTENCY_KEY": key} if key is not None else {}
        return self.client_for(user).post(url, body, format="json", **headers)

    def job_in(self, state, user=None, **fields):
        response = self.submit(user or self.anna)
        ImportJob.objects.filter(id=response.data["id"]).update(state=state, **fields)
        return ImportJob.objects.get(id=response.data["id"])

W, O, S = "worker", "owner", "service"

# 03-CONTRACTS.md section 4, typed out independently of services/jobs.py.
CONTRACT_ROWS = {
    ("created", "validating"): {W},
    ("created", "cancelled"): {O},
    ("validating", "parsing"): {W},
    ("validating", "failed"): {W},
    ("validating", "cancelled"): {O},
    ("parsing", "extracting"): {W},
    ("parsing", "failed"): {W},
    ("parsing", "cancelled"): {O},
    ("extracting", "reconciling"): {W},
    ("extracting", "partially_completed"): {W},
    ("extracting", "failed"): {W},
    ("extracting", "cancelled"): {O},
    ("reconciling", "review_required"): {W},
    ("reconciling", "committing"): {W},
    ("reconciling", "failed"): {W},
    ("review_required", "committing"): {O},
    ("review_required", "completed"): {O},
    ("review_required", "partially_completed"): {O},
    ("review_required", "cancelled"): {O},
    ("committing", "review_required"): {S},
    ("committing", "completed"): {S},
    ("committing", "partially_completed"): {S},
    ("committing", "failed"): {S},
    ("failed", "created"): {O},
    ("partially_completed", "created"): {O},
}


class S13ImportJobsTests(ImportApiTestCase):
    def test_submit_returns_job_id(self):
        """S1.3: A user can submit material and receive a job ID."""
        response = self.submit(self.anna)
        self.assertEqual(response.status_code, 201)
        job = ImportJob.objects.get(id=response.data["id"])
        self.assertEqual((job.created_by_id, job.state, job.method), (self.anna.id, "created", "paste"))
        self.assertEqual(str(job.space_id), response.data["space_id"])
        self.assertEqual(job.space_id, authz.resolve_personal_space(self.anna).space_id)
        self.assertNotIn("input_text", response.data)
        self.assertNotIn("content", response.data)

    def test_foreign_job_is_404(self):
        """S1.3: A user cannot inspect another user's job."""
        job_id = self.submit(self.anna).data["id"]
        eve = self.client_for(self.eve)
        for response in (
            eve.get(f"{ME}{job_id}/"),
            eve.post(f"{ME}{job_id}/retry/", {}, format="json"),
            eve.post(f"{ME}{job_id}/cancel/", {}, format="json"),
            eve.get(f"{org(self.red.id)}{job_id}/"),
        ):
            self.assertEqual((response.status_code, response.data["code"]), (404, "not_found"))
        self.assertEqual(eve.get(ME).data["results"], [])
        self.assertEqual(ImportJob.objects.get(id=job_id).state, "created")

    def test_idempotency_key_prevents_duplicate_jobs(self):
        """S1.3: Duplicate requests with the same idempotency key do not create duplicate jobs."""
        first = self.submit(self.anna, key="key-1")
        again = self.submit(self.anna, key="key-1")
        self.assertEqual((first.status_code, again.status_code), (201, 200))
        self.assertEqual(first.data["id"], again.data["id"])
        self.assertEqual(ImportJob.objects.filter(created_by=self.anna).count(), 1)
        other_body = self.submit(self.anna, {"method": "paste", "content": "Something else."}, key="key-1")
        other_space = self.submit(self.anna, url=org(self.red.id), key="key-1")
        for response in (other_body, other_space):
            self.assertEqual((response.status_code, response.data["code"]), (409, "idempotency_conflict"))
        self.assertEqual(self.submit(self.eve, key="key-1").status_code, 201)  # keys are per user

    def test_invalid_transition_rejected(self):
        """S1.3: Invalid state transitions are rejected."""
        # Every (from, to, actor) triple: allowed exactly when it is a row of
        # 03-CONTRACTS.md section 4 (CONTRACT_ROWS below), rejected otherwise.
        for current in jobs.STATES:
            for to in jobs.STATES:
                for actor in sorted(jobs.ACTORS):
                    with self.subTest(current=current, to=to, actor=actor):
                        if actor in CONTRACT_ROWS.get((current, to), ()):
                            self.assertEqual(jobs.transition(current, to, actor=actor), to)
                        else:
                            with self.assertRaises(jobs.InvalidTransition) as raised:
                                jobs.transition(current, to, actor=actor)
                            self.assertEqual(raised.exception.code, "invalid_state_transition")

    def test_failed_job_retry_is_safe(self):
        """S1.3: Failed jobs can be retried safely where permitted."""
        job = self.job_in("failed", error={"code": "extraction_failed", "message": "x", "retryable": True})
        anna = self.client_for(self.anna)
        response = anna.post(f"{ME}{job.id}/retry/", {}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertEqual((response.data["state"], response.data["attempt"], response.data["error"]), ("created", 2, None))
        again = anna.post(f"{ME}{job.id}/retry/", {}, format="json")  # created -> created is not a move
        self.assertEqual((again.status_code, again.data["code"]), (409, "invalid_state_transition"))
        ImportJob.objects.filter(id=job.id).update(state="failed", attempt=3)
        spent = anna.post(f"{ME}{job.id}/retry/", {}, format="json")
        self.assertEqual((spent.status_code, ImportJob.objects.get(id=job.id).attempt), (409, 3))
        events = MemoryEvent.objects.filter(import_job=job)
        self.assertEqual(events.filter(event_type="job.retried").count(), 1)
        self.assertEqual(
            events.get(event_type="job.state_changed").payload, {"from": "failed", "to": "created", "attempt": 2}
        )
        partial = self.job_in("partially_completed")
        self.assertEqual(anna.post(f"{ME}{partial.id}/retry/", {}, format="json").status_code, 202)

    def test_error_envelope_has_no_content(self):
        """S1.3: [03-CONTRACTS.md section 1.1] Error responses use the envelope and never echo submitted content."""
        responses = [
            self.submit(self.anna, {"method": "paste", "content": SECRET * 10_000}),
            self.submit(self.anna, {"method": "paste", "content": "ok", "notes": SECRET}),
            self.submit(self.anna, {"method": "manual", "content": SECRET}),
            self.submit(self.anna, {"method": SECRET, "content": "ok"}),
            self.submit(self.anna, key="k" * 129),
            self.submit(self.dora, {"method": "paste", "content": SECRET}, url=org(self.red.id)),
            self.submit(self.eve, {"method": "paste", "content": SECRET}, url=org(self.red.id)),
            APIClient().post(ME, {"method": "paste", "content": SECRET}, format="json"),
        ]
        self.submit(self.anna, {"method": "paste", "content": SECRET}, key="dup")
        responses.append(self.submit(self.anna, {"method": "paste", "content": SECRET + "!"}, key="dup"))
        for response in responses:
            with self.subTest(status=response.status_code):
                self.assertGreaterEqual(response.status_code, 400)
                self.assertIn("detail", response.data)
                self.assertIn("code", response.data)
                self.assertNotIn(SECRET, response.content.decode())


class S13ImportApiTests(ImportApiTestCase):
    def test_list_is_paged_filtered_and_scoped(self):
        for _ in range(3):
            self.submit(self.anna)
        self.submit(self.anna, url=org(self.red.id))
        self.job_in("failed")
        anna = self.client_for(self.anna)
        page = anna.get(ME, {"page_size": 2})
        self.assertEqual((len(page.data["results"]), page.data["pagination"]["count"]), (2, 4))
        self.assertEqual(len(anna.get(ME, {"state": "failed"}).data["results"]), 1)
        self.assertEqual(anna.get(ME, {"state": "nope"}).status_code, 400)
        self.assertEqual(anna.get(org(self.red.id)).data["pagination"]["count"], 1)

    def test_cancel_ends_the_job_and_forgets_the_text(self):
        job_id = self.submit(self.anna).data["id"]
        anna = self.client_for(self.anna)
        response = anna.post(f"{ME}{job_id}/cancel/", {}, format="json")
        self.assertEqual((response.status_code, response.data["state"]), (200, "cancelled"))
        self.assertIsNotNone(response.data["finished_at"])
        self.assertEqual(ImportJob.objects.get(id=job_id).input_text, "")
        self.assertEqual(anna.post(f"{ME}{job_id}/cancel/", {}, format="json").status_code, 409)

    def test_cancel_in_review_skips_pending_candidates(self):
        job = self.job_in("review_required")
        claim = {"kind": "preference", "subject": "user", "predicate": "drinks", "value": "oolong"}
        candidate = MemoryCandidate.objects.create(
            space_id=job.space_id, import_job=job, claim_type="explicit", confidence=0.9,
            dedup_key=claim_hash(**claim), **claim,
        )
        self.client_for(self.anna).post(f"{ME}{job.id}/cancel/", {}, format="json")
        candidate.refresh_from_db()
        self.assertEqual(candidate.status, "skipped")

    def test_intern_may_read_but_not_submit(self):
        url = org(self.red.id)
        self.assertEqual(self.client_for(self.dora).get(url).status_code, 200)
        self.assertEqual(self.submit(self.dora, url=url).status_code, 403)
        self.assertEqual(self.submit(self.anna, url=url).status_code, 201)

    def test_manual_claim_becomes_one_memory(self):
        body = {"method": "manual", "claim": {"kind": "preference", "subject": "user",
                                              "predicate": "drinks", "value": "oolong", "tags": ["tea"]}}
        first = self.submit(self.anna, body, key="m-1")
        self.assertEqual((first.status_code, first.data["state"], first.data["counts"]["applied"]), (201, "completed", 1))
        self.assertEqual(self.submit(self.anna, body, key="m-1").data["id"], first.data["id"])
        self.assertEqual(CanonicalMemory.objects.filter(space_id=first.data["space_id"]).count(), 1)

    def test_request_policy_can_only_be_stricter(self):
        space_id = authz.resolve_personal_space(self.anna).space_id
        ProcessingPolicy.objects.create(space_id=space_id, name="mine", allow_external_extraction=False)
        loose = self.submit(self.anna, {"method": "paste", "content": "x", "policy": {"allow_external_extraction": True}})
        self.assertFalse(loose.data["policy"]["allow_external_extraction"])
        strict = self.submit(self.eve, {"method": "paste", "content": "x", "policy": {"allow_external_extraction": False}})
        self.assertFalse(strict.data["policy"]["allow_external_extraction"])
        self.assertTrue(self.submit(self.eve).data["policy"]["allow_external_extraction"])

    def test_move_sets_times_and_records_ids_only(self):
        job_id = self.submit(self.anna).data["id"]
        job = jobs.move(job_id, "validating", actor=jobs.WORKER)
        self.assertIsNotNone(job.started_at)
        self.assertIsNone(job.finished_at)
        with self.assertRaises(jobs.InvalidTransition):
            jobs.move(job_id, "completed", actor=jobs.WORKER)
        event = MemoryEvent.objects.get(import_job_id=job_id, event_type="job.state_changed")
        self.assertEqual(event.payload, {"from": "created", "to": "validating", "attempt": 1})
        self.assertIsNone(event.actor)
        created = MemoryEvent.objects.get(import_job_id=job_id, event_type="job.created")
        self.assertNotIn("oolong", str(created.payload))


class S13StateMachineRulesTests(SimpleTestCase):
    """Properties of the section 4 table that the roadmap calls out by name."""

    def test_table_matches_contract_exactly(self):
        self.assertEqual({k: set(v) for k, v in jobs.TRANSITIONS.items()}, CONTRACT_ROWS)
        for current in jobs.STATES:
            self.assertEqual(jobs.ALLOWED[current], {to for (f, to) in CONTRACT_ROWS if f == current})

    def test_completed_only_through_review_or_commit(self):
        """S1.3: a job is never completed because extraction finished."""
        sources = {f for (f, to) in jobs.TRANSITIONS if to == "completed"}
        self.assertEqual(sources, {"review_required", "committing"})

    def test_terminal_states(self):
        self.assertEqual(jobs.TERMINAL, {"completed", "partially_completed", "failed", "cancelled"})
        self.assertEqual(jobs.ALLOWED["completed"], set())
        self.assertEqual(jobs.ALLOWED["cancelled"], set())
        self.assertEqual(jobs.ALLOWED["failed"], {"created"})  # retry only
        self.assertEqual(jobs.ALLOWED["partially_completed"], {"created"})

    def test_states_match_import_job_model(self):
        """jobs.py stays ORM-free, so pin its states to M1's ImportJob.State."""
        from universal_memory.models import ImportJob

        self.assertEqual(set(jobs.STATES), set(ImportJob.State.values))

    def test_unknown_state_or_actor_rejected(self):
        for current, to, actor in [("nope", "created", O), ("created", "nope", W), ("created", "validating", "admin")]:
            with self.subTest(current=current, to=to, actor=actor):
                with self.assertRaises(jobs.InvalidTransition):
                    jobs.transition(current, to, actor=actor)


MARKER = "ZZ-SUBMITTED-TEXT-MARKER-7f3a"


class S13CreateImportSerializerTests(SimpleTestCase):
    def validate(self, body):
        s = CreateImportSerializer(data=body)
        return s.is_valid(), s

    def test_valid_paste(self):
        ok, s = self.validate({"method": "paste", "content": "I like tea.", "title": "Notes"})
        self.assertTrue(ok, s.errors)
        self.assertEqual(s.validated_data["source_provider"], "other")

    def test_backend_assigned_fields_rejected(self):
        for field in ("owner", "space", "space_id", "created_by", "sensitivity", "verification_status"):
            with self.subTest(field=field):
                ok, s = self.validate({"method": "paste", "content": "x", field: "someone-else"})
                self.assertFalse(ok)
                self.assertIn(field, s.errors)

    def test_unknown_nested_keys_rejected(self):
        ok, s = self.validate({"method": "paste", "content": "x", "policy": {"retain_raw_archive": True}})
        self.assertFalse(ok)
        ok, s = self.validate({"method": "manual", "claim": {
            "kind": "fact", "subject": "me", "predicate": "likes", "value": "tea", "claim_type": "explicit"}})
        self.assertFalse(ok)

    @override_settings(UM_IMPORT_MAX_TEXT_CHARS=10)
    def test_content_cap_from_settings_and_not_echoed(self):
        ok, s = self.validate({"method": "paste", "content": MARKER})
        self.assertFalse(ok)
        self.assertIn("content", s.errors)
        self.assertNotIn(MARKER, str(s.errors))

    def test_content_keeps_html_and_drops_control_chars(self):
        ok, s = self.validate({"method": "paste", "content": "<b>tea</b>\x00\x07 ok\n"})
        self.assertTrue(ok, s.errors)
        self.assertEqual(s.validated_data["content"], "<b>tea</b> ok\n")

    def test_blank_content_rejected(self):
        for content in ("", "   ", "\x00\x01"):
            with self.subTest(content=content):
                self.assertFalse(self.validate({"method": "paste", "content": content})[0])

    def test_title_is_cleaned(self):
        ok, s = self.validate({"method": "paste", "content": "x", "title": "<script>x</script>Hi <i>there</i>"})
        self.assertTrue(ok, s.errors)
        self.assertEqual(s.validated_data["title"], "Hi there")

    def test_manual_needs_claim_and_no_content(self):
        claim = {"kind": "fact", "subject": "me", "predicate": "likes", "value": "tea"}
        self.assertTrue(self.validate({"method": "manual", "claim": claim})[0])
        self.assertFalse(self.validate({"method": "manual"})[0])
        self.assertFalse(self.validate({"method": "manual", "claim": claim, "content": "x"})[0])
        self.assertFalse(self.validate({"method": "paste", "content": "x", "claim": claim})[0])
        self.assertFalse(self.validate({"method": "paste"})[0])


class S13FingerprintTests(SimpleTestCase):
    def test_stable_and_sensitive(self):
        a = fingerprint({"method": "paste", "content": "x", "policy": {"require_review": True}})
        b = fingerprint({"policy": {"require_review": True}, "content": "x", "method": "paste"})
        c = fingerprint({"method": "paste", "content": "y", "policy": {"require_review": True}})
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertRegex(a, r"^[0-9a-f]{64}$")

    def test_same_validated_body_same_fingerprint(self):
        bodies = [{"method": "paste", "content": "x"}, {"content": "x", "method": "paste", "source_provider": "other"}]
        prints = set()
        for body in bodies:
            s = CreateImportSerializer(data=body)
            self.assertTrue(s.is_valid(), s.errors)
            prints.add(fingerprint(s.validated_data))
        self.assertEqual(len(prints), 1)
