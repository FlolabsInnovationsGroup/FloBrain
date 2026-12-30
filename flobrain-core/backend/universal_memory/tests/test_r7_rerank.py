"""Universal Memory tests for R7

Owner seat: M4. Roadmap task(s): R7.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R7RerankTestsUnit(SimpleTestCase):
    def test_scores_in_unit_range_and_texts_cut(self):
        """R7: rerank.order gives each of the top 40 a score from 0 to 1; each text is cut to about 300 tokens."""
        self.skipTest("R7 not implemented")

    def test_failure_keeps_merge_order(self):
        """R7: On failure keep the merge order and log it."""
        self.skipTest("R7 not implemented")


class R7RerankTestsDb(TestCase):
    def test_better_first_hit_rank_on_question_set(self):
        """R7: Better first-hit rank on the question set."""
        self.skipTest("R7 not implemented")
