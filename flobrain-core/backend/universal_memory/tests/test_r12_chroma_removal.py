"""Universal Memory tests for R12

Owner seat: M1. Roadmap task(s): R12.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase


class R12ChromaRemovalTests(SimpleTestCase):
    def test_chroma_and_dead_modules_removed(self):
        """R12: chromadb is out of the requirements; the MEMORY_VECTOR_* settings and the vector code in memory/tier_2.py are gone; the flag has been on in production for two weeks."""
        self.skipTest("R12 not implemented")
