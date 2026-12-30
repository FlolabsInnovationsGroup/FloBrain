"""Universal Memory tests for R3

Owner seat: M1. Roadmap task(s): R3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R3PgvectorStoreTestsDb(TestCase):
    def test_vector_extension_available_on_postgres(self):
        """R3: SELECT '[1,2,3]'::vector works in dev, CI and staging, and the search tests run on Postgres in CI."""
        self.skipTest("R3 not implemented")

    def test_index_tables_rebuild_from_sources(self):
        """R3: Each table can be rebuilt from its source by one command, and the row counts match the source."""
        self.skipTest("R3 not implemented")


class R3PgvectorStoreTestsUnit(SimpleTestCase):
    def test_embed_returns_384_dimensions(self):
        """R3: 384 numbers per text. The one place to swap the model (embed)."""
        self.skipTest("R3 not implemented")
