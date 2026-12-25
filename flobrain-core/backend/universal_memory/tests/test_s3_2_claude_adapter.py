"""Universal Memory tests for S3.2

Owner seat: M2. Roadmap task(s): S3.2.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase


class S32ClaudeAdapterTests(TestCase):
    def test_claude_fixtures_and_unsupported_formats(self):
        """S3.2: Validated Claude fixtures produce the expected normalized records and unsupported formats fail without corrupting import jobs."""
        self.skipTest("S3.2 not implemented")
