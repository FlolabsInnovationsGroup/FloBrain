"""Universal Memory tests for S2.3

Owner seat: M3. Roadmap task(s): S2.3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase


class S23BatchProcessingTests(TestCase):
    def test_failed_batch_resumes_from_checkpoint(self):
        """S2.3: A failed batch does not require restarting the entire archive."""
        self.skipTest("S2.3 not implemented")

    def test_retry_does_not_duplicate_records(self):
        """S2.3: Successfully processed records are not duplicated on retry."""
        self.skipTest("S2.3 not implemented")

    def test_progress_counters_accurate(self):
        """S2.3: Job progress is accurate."""
        self.skipTest("S2.3 not implemented")

    def test_partial_import_reported(self):
        """S2.3: Partial imports are reported explicitly."""
        self.skipTest("S2.3 not implemented")
