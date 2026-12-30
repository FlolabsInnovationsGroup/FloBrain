"""End-to-end Flow A: Basic memory import

Owner seat: M4. Roadmap task(s): S1.6.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase


class E2eFlowABasicImportTests(TestCase):
    def test_flow_a_basic_memory_import(self):
        """Roadmap 16.5 Flow A: Basic memory import.

        User submits text
        -> Import job created
        -> Extraction executed
        -> Candidate generated
        -> User approves
        -> Canonical memory stored
        -> Memory retrieved

        Passable from S1.6."""
        self.skipTest("S1.6 not implemented")
