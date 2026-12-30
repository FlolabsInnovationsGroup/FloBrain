"""Universal Memory tests for R4

Owner seat: M2, M1. Roadmap task(s): R4.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase


class R4MemoriesIndexTests(TestCase):
    def test_worker_fills_embedding_after_commit(self):
        """R4: The team's one write service. A worker fills embedding."""
        self.skipTest("R4 not implemented")

    def test_revoke_clears_embedding_and_search(self):
        """R4: A delete hides the memory at once and clears its embedding and search values in the same change."""
        self.skipTest("R4 not implemented")

    def test_legacy_move_counts_match_and_is_repeatable(self):
        """R4: Counts match the old store; content_hash makes the command safe to repeat; is_excluded and superseded rows skipped."""
        self.skipTest("R4 not implemented")
