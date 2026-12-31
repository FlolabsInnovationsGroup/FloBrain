"""M3 retrieval: spaces picked per question, widening, and the budget fit (the spaces change of 2026-12-30).

Owner seat: M3. Not a skeleton: these prove M3's own rules from SPACES-CHANGE-2026-12-30.md.
"""
from dataclasses import dataclass

from django.test import TestCase, override_settings

from teams.models import Team, TeamMember
from universal_memory.models import MemoryCategory
from universal_memory.retrieval import budget, orchestrator, router, spaces
from universal_memory.services import authz
from users.models import User


@dataclass(frozen=True)
class Hit:
    key: str
    index: str = "memories"
    row_id: str = ""
    score: float = 1.0
    text: str = ""
    data_class: int = 1
    may_leave: bool = True
    source: tuple = ()


class FakeSearch:
    def __init__(self, narrow, wide=(), other=()):
        self.answers, self.plans = {True: narrow, False: wide}, []
        self.other = other

    def find(self, plan, ctx):
        self.plans.append(plan)
        return [*self.answers[plan.spaces is not None], *(self.other if len(plan.indexes) > 1 else ())]


class SpacePickTests(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna)

    def test_question_words_pick_spaces_and_the_two_are_always_in(self):
        self.assertEqual(spaces.pick(self.ctx, "How much was the electricity bill?"), ("About me", "Money", "Other"))
        self.assertEqual(spaces.pick(self.ctx, "Which courses did I take?"), ("About me", "Academics", "Other"))
        self.assertEqual(spaces.pick(self.ctx, "hello there"), ("About me", "Other"))
        MemoryCategory.objects.create(space_id=self.ctx.space_id, name="Garden", description="Plants and the shed.")
        self.assertIn("Garden", spaces.pick(self.ctx, "when did I paint the shed"))

    def test_a_renamed_space_is_found_by_its_new_name_and_a_team_by_its_own(self):
        MemoryCategory.objects.filter(space_id=self.ctx.space_id, name="Work").update(name="Startup", description="")
        self.assertCountEqual(spaces.pick(self.ctx, "my startup's investors"), ("About me", "Startup", "Other"))
        red = Team.objects.create(name="Red", created_by=self.anna)
        TeamMember.objects.create(team=red, user=self.anna, role="lead")
        team_ctx = authz.resolve_org_space(self.anna, red.id)
        MemoryCategory.objects.create(space_id=team_ctx.space_id, name="Launch", description="Release dates.")
        self.assertEqual(spaces.pick(team_ctx, "the release date"), ("Launch",))  # a team has no starters
        self.assertEqual(router.route(team_ctx, "the release date").spaces, ("Launch",))


class WideningTests(TestCase):
    def setUp(self):
        self.ctx = authz.resolve_personal_space(User.objects.create(email="anna@example.test"))
        self.plan = router.route(self.ctx, "How much was the electricity bill last winter, roughly?")

    def test_too_few_hits_search_every_space_and_keep_their_place(self):
        engine = FakeSearch([Hit("memories:1"), Hit("memories:2")], [Hit("memories:2"), Hit("memories:3")],
                            other=[Hit("knowledge:9", index="knowledge")])
        found = orchestrator.search(engine, self.plan, self.ctx)
        self.assertTrue(found.widened)
        self.assertEqual([hit.key for hit in found.items], ["memories:1", "memories:2", "knowledge:9", "memories:3"])
        self.assertEqual([(plan.indexes, plan.spaces) for plan in engine.plans[1:]], [(("memories",), None)])

    @override_settings(RETRIEVAL_SPACE_WIDEN_MIN_HITS=2)
    def test_enough_hits_or_no_memory_index_do_not_widen(self):
        engine = FakeSearch([Hit("memories:1"), Hit("memories:2")])
        self.assertFalse(orchestrator.search(engine, self.plan, self.ctx).widened)
        website = authz.AuthContext(None, None, None, None, None, frozenset({authz.SEARCH}), reader="website", ceiling=0)
        site_plan = router.route(website, "opening hours of the office in Lisbon")
        self.assertIsNone(site_plan.spaces)
        self.assertFalse(orchestrator.search(FakeSearch([]), site_plan, website).widened)


class FitTests(TestCase):
    def test_items_fit_best_first_and_a_smaller_one_may_follow(self):
        kept, used = budget.fit(["x" * 40, "y" * 400, "z" * 8], 15)  # 10, 100 and 2 tokens
        self.assertEqual((kept, used), ([0, 2], 12))
