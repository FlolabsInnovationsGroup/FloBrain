"""Universal Memory tests for R2

Owner seat: M4. Roadmap task(s): R2.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R2QuestionSetTestsUnit(SimpleTestCase):
    def test_question_set_loads_and_validates(self):
        """R2: 30 to 50 real questions over synthetic or consented data. One set, shared with the memory team."""
        self.skipTest("R2 not implemented")


class R2QuestionSetTestsDb(TestCase):
    def test_runner_reports_baseline_metrics(self):
        """R2: Numbers for the old search exist (recall at 5 and at 10, rank of the first right hit, median and p95 time, tokens and cost)."""
        self.skipTest("R2 not implemented")
