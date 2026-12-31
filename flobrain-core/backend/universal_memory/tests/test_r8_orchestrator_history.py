"""Universal Memory tests for R8

Owner seat: M3, M4. Roadmap task(s): R8.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import SimpleTestCase, TestCase


class R8OrchestratorHistoryTestsDb(TestCase):
    def test_dynamic_budgets_differ_per_question(self):
        """R8: No old constant is still read, and the log shows different counts and budgets for an easy and a hard question."""
        self.skipTest("R8 not implemented")

    def test_recent_turns_read_bounded_rows(self):
        """R8: A chat of 2,000 messages reads as many rows per send as a chat of 50."""
        self.skipTest("R8 not implemented")

    def test_large_attachment_stays_under_ceiling(self):
        """R8: A 300-page attachment stays under the ceiling (only matching chunks are sent)."""
        self.skipTest("R8 not implemented")

    def test_old_turn_recalled_when_needed(self):
        """R8: A fact from turn 12 is recalled at turn 900."""
        self.skipTest("R8 not implemented")

    def test_room_budget_and_website_hard_cap(self):
        """R8: Rooms use the same function with chat_kind='room'; the website chat keeps one fixed cap."""
        self.skipTest("R8 not implemented")


class R8OrchestratorHistoryTestsUnit(SimpleTestCase):
    def test_ceiling_is_the_smallest_of_limits(self):
        """R8: ceiling = the smallest of: the model's window minus answer room and fixed prompt, the plan's cap, the caller's ceiling."""
        from universal_memory.retrieval.budget import ModelInfo, ceiling

        model = ModelInfo("m", window_tokens=8000, fixed_prompt_tokens=1000)  # 8000 * 0.75 - 1000 = 5000
        self.assertEqual(ceiling(model, reader="main_chat"), 5000)
        self.assertEqual(ceiling(model, reader="main_chat", plan_cap=3000), 3000)
        self.assertEqual(ceiling(model, reader="main_chat", plan_cap=3000, caller_ceiling=1200), 1200)
        self.assertEqual(ceiling(model, reader="main_chat", caller_ceiling=99999), 5000)  # a limit, not a target
        self.assertEqual(ceiling(ModelInfo(window_tokens=1000, fixed_prompt_tokens=900), reader="buddy"), 0)
        self.assertEqual(ceiling(ModelInfo(), reader="main_chat"), 12000)  # the default window, 16000
        self.assertEqual(ceiling(model, reader="website"), 1500)  # the website chat's fixed cap
