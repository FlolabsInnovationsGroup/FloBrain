"""Universal Memory tests for S3.1

Owner seat: M1. Roadmap task(s): S3.1.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase


class S31AdapterInterfaceTests(SimpleTestCase):
    def test_new_adapter_needs_no_model_or_pipeline_change(self):
        """S3.1: A new provider can be integrated without modifying the canonical memory models or rewriting the extraction pipeline."""
        self.skipTest("S3.1 not implemented")
