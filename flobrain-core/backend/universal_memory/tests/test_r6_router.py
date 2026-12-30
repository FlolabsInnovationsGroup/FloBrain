"""Universal Memory tests for R6

Owner seat: M3. Roadmap task(s): R6.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R6RouterTestsUnit(SimpleTestCase):
    def test_model_can_only_drop_indexes(self):
        """R6: Rules run first, with no model. The model may only drop indexes from that list. It can never add one."""
        self.skipTest("R6 not implemented")

    def test_fallback_rules_and_one_query(self):
        """R6: With the model call switched off the pipeline still answers (rules only, one query)."""
        self.skipTest("R6 not implemented")

    def test_short_lookup_gets_one_query(self):
        """R6: A short or exact lookup (an id, a code, four words or fewer) gets one query and no rewrite."""
        self.skipTest("R6 not implemented")


class R6RouterTestsDb(TestCase):
    def test_plan_is_logged_with_request_id(self):
        """R6: Every request has its plan in the log."""
        self.skipTest("R6 not implemented")
