"""Universal Memory tests for R5

Owner seat: M2. Roadmap task(s): R5.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R5HybridSearchTestsDb(TestCase):
    def test_exact_and_meaning_hits_both_found(self):
        """R5: A memory found only by an exact code and one found only by meaning both come back."""
        self.skipTest("R5 not implemented")

    def test_no_row_outside_scope(self):
        """R5: No test can make a row outside the scope appear. Filters are inside the SQL."""
        self.skipTest("R5 not implemented")

    def test_embedding_failure_falls_back_to_keyword(self):
        """R5: If embedding fails, run the keyword search alone and log it."""
        self.skipTest("R5 not implemented")


class R5HybridSearchTestsUnit(SimpleTestCase):
    def test_rrf_merge_order(self):
        """R5: Merge by rank: score[key] += 1 / (k + rank) over every list."""
        self.skipTest("R5 not implemented")
