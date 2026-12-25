"""Universal Memory tests for R1

Owner seat: M4. Roadmap task(s): R1.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase


class R1ModelServiceClientTests(SimpleTestCase):
    def test_echoed_input_is_treated_as_failure(self):
        """R1: A failed model call must return an error. Today it returns HTTP 200 with the input text; the client must detect it and raise ExtractionUnavailable."""
        self.skipTest("R1 not implemented")

    def test_reply_limit_is_passed_per_call(self):
        """R1: The reply limit is a parameter of the call (today 256 tokens by default)."""
        self.skipTest("R1 not implemented")

    def test_token_usage_is_logged_without_text(self):
        """R1: Return token usage, so the cost of each request can be logged."""
        self.skipTest("R1 not implemented")
