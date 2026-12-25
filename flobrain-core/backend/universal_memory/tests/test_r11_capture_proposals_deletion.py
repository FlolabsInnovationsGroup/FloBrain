"""Universal Memory tests for R11

Owner seat: M4, M3, M2. Roadmap task(s): R11.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase


class R11CaptureProposalsDeletionTests(TestCase):
    def test_native_capture_on_and_off(self):
        """R11: With capture on, a fact said in chat shows up as a candidate with its source message within a minute. With it off, nothing is written."""
        self.skipTest("R11 not implemented")

    def test_buddy_proposal_stored_and_counted(self):
        """R11: Every proposal carries an evidence reference and is stored with proposed_by_buddy at the buddy's data class or higher; six outcomes counted separately."""
        self.skipTest("R11 not implemented")

    def test_delete_every_copy_and_account_deletion(self):
        """R11: Deleting removes the memory, its vectors, its summaries and its originals, in every layer; account deletion clears all four indexes."""
        self.skipTest("R11 not implemented")

    def test_compression_keeps_needed_detail(self):
        """R11: Answers from short memories plus originals are as good as from originals alone (compression keeps needed detail)."""
        self.skipTest("R11 not implemented")
