"""Universal Memory tests for S1.3

Owner seat: M3. Roadmap task(s): S1.3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase, override_settings

from universal_memory.api.serializers.imports import CreateImportSerializer
from universal_memory.services import jobs
from universal_memory.services.ingestion import fingerprint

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


class S13ImportJobsTests(TestCase):
    def test_submit_returns_job_id(self):
        """S1.3: A user can submit material and receive a job ID."""
        self.skipTest("S1.3 not implemented")

    def test_foreign_job_is_404(self):
        """S1.3: A user cannot inspect another user's job."""
        self.skipTest("S1.3 not implemented")

    def test_idempotency_key_prevents_duplicate_jobs(self):
        """S1.3: Duplicate requests with the same idempotency key do not create duplicate jobs."""
        self.skipTest("S1.3 not implemented")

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
        self.skipTest("S1.3 not implemented")

    def test_error_envelope_has_no_content(self):
        """S1.3: [03-CONTRACTS.md section 1.1] Error responses use the envelope and never echo submitted content."""
        self.skipTest("S1.3 not implemented")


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
