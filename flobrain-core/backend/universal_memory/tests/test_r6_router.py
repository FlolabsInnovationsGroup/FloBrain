"""Universal Memory tests for R6

Owner seat: M3. Roadmap task(s): R6.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from unittest import mock
from uuid import uuid4

from django.test import SimpleTestCase, TestCase

from universal_memory.core.access.context import ALL_SCOPES, PERSONAL, AuthContext
from universal_memory.retrieval import router
from users.models import User
from universal_memory.services import authz

QUESTION = "what did I decide about the garden fence with my neighbour last spring"


def personal_ctx():
    return AuthContext(uuid4(), uuid4(), PERSONAL, None, None, ALL_SCOPES, request_id="req-1")


@mock.patch("universal_memory.retrieval.spaces.pick", return_value=("About me", "Home", "Other"))
class R6RouterTestsUnit(SimpleTestCase):
    def test_model_can_only_drop_indexes(self, _pick):
        """R6: Rules run first, with no model. The model may only drop indexes from that list. It can never add one."""
        seen = []

        def planner(question, indexes, limit):
            seen.append(indexes)
            return {"indexes": ["documents", "memories", "secret_index"], "queries": ["garden fence decision"]}

        plan = router.route(personal_ctx(), QUESTION, planner=planner)
        self.assertEqual(seen, [("memories", "knowledge", "history", "documents")])  # the rules' list came first
        self.assertEqual((plan.indexes, plan.source), (("memories", "documents"), "planner"))  # rules' order
        self.assertEqual(plan.queries, (QUESTION, "garden fence decision"))
        website = AuthContext(None, None, None, None, None, frozenset({authz.SEARCH}), reader="website", ceiling=0)
        everything = router.route(website, QUESTION, planner=lambda *a: {"indexes": ["memories", "knowledge"]})
        self.assertEqual(everything.indexes, ("knowledge",))
        nothing_left = router.route(personal_ctx(), QUESTION, planner=lambda *a: {"indexes": ["secret_index"]})
        self.assertEqual((nothing_left.source, nothing_left.fallback), ("rules", "invalid_output"))

    def test_fallback_rules_and_one_query(self, _pick):
        """R6: With the model call switched off the pipeline still answers (rules only, one query)."""
        def broken(*args):
            raise ConnectionError("down")

        def slow(*args):
            raise TimeoutError()

        answers = [(None, None), (broken, "planner_error"), (slow, "timeout"), (lambda *a: "text", "invalid_output"),
                   (lambda *a: {"indexes": "memories"}, "invalid_output"),
                   (lambda *a: {"indexes": ["memories"], "queries": [3]}, "invalid_output")]
        for planner, reason in answers:
            plan = router.route(personal_ctx(), QUESTION, planner=planner)
            self.assertEqual((plan.indexes, plan.queries, plan.source, plan.fallback),
                             (("memories", "knowledge", "history", "documents"), (QUESTION,), "rules", reason))
            self.assertEqual(plan.spaces, ("About me", "Home", "Other"))
        many = router.route(personal_ctx(), QUESTION, planner=lambda *a: {"indexes": ["memories"],
                                                                         "queries": [f"q{n}" for n in range(9)]})
        self.assertEqual(len(many.queries), 5)  # RETRIEVAL_MAX_QUERIES

    def test_short_lookup_gets_one_query(self, _pick):
        """R6: A short or exact lookup (an id, a code, four words or fewer) gets one query and no rewrite."""
        called = []
        planner = lambda *a: called.append(a) or {"indexes": ["memories"], "queries": ["rewrite"]}  # noqa: E731
        for question in ("my blood type", "Where is ticket E-4471 now, and who was it assigned to before?",
                         'the note that said "blue door" about the house we visited', "order 2026123199 status please now"):
            plan = router.route(personal_ctx(), question, planner=planner)
            self.assertEqual((plan.short, len(plan.queries), plan.source), (True, 1, "rules"), question)
        self.assertEqual(called, [])
        self.assertFalse(router.is_short("which language do I like best for work"))


class R6RouterTestsDb(TestCase):
    def test_plan_is_logged_with_request_id(self):
        """R6: Every request has its plan in the log."""
        ctx = authz.resolve_personal_space(User.objects.create(email="anna@example.test"))
        with self.assertLogs("universal_memory.retrieval", "INFO") as logs:
            router.route(ctx, QUESTION)
            router.route(ctx, "my blood type")
        self.assertEqual(len(logs.records), 2)
        record = logs.records[0]
        self.assertEqual(record.request_id, ctx.request_id)
        self.assertEqual(record.plan["indexes"], ["memories", "knowledge", "history", "documents"])
        self.assertEqual((record.plan["queries"], record.plan["source"]), (1, "rules"))
        for record in logs.records:
            self.assertNotIn("garden", str(record.__dict__))
            self.assertNotIn("blood", str(record.__dict__))
