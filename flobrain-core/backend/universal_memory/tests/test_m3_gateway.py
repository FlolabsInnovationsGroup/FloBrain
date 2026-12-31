"""M3 gateway (R9 M3 part, S4.3): the order of steps, the second lock, ranking and the budget.

Owner seat: M3. The search is a stand-in until M2's hybrid search is plugged in (PR 4c).
"""
from dataclasses import dataclass, field
from unittest import mock

from django.test import TestCase, override_settings

from universal_memory.core.access.resolve import BuddyGrant
from universal_memory.models import MemoryEvent
from universal_memory.retrieval.budget import ModelInfo
from universal_memory.services import ai_service, authz, gateway
from users.models import User

MODEL = ModelInfo("test-model", window_tokens=8000)


@dataclass(frozen=True)
class Hit:
    key: str
    index: str = "memories"
    row_id: str = ""
    score: float = 0.5
    text: str = "Prefers Python"
    data_class: int = 1
    may_leave: bool = True
    source: dict = field(default_factory=dict)


class FakeSearch:
    def __init__(self, *hits):
        self.hits, self.calls = list(hits), []

    def find(self, plan, ctx):
        self.calls.append((plan, ctx))
        return self.hits if plan.spaces is not None or len(plan.indexes) > 1 else []


def hits(count, **kw):
    return [Hit(f"memories:{n}", row_id=str(n), **kw) for n in range(count)]


def keep_order(question, items):
    return list(items), None


def grant_is(grant):
    """The buddy registry's answer, for the whole call: the gateway reads it again before searching."""
    return mock.patch("universal_memory.core.directory.FloBrainDirectory.buddy_grant", return_value=grant)


def buddy_ctx(user, grant):
    with grant_is(grant):
        return authz.resolve_buddy(user, "buddy-1", purpose="answer_question")


def disclosures():
    return MemoryEvent.objects.filter(event_type="memory.disclosed")


class GatewayTests(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna, purpose="answer_question")

    def ask(self, engine, ctx=None, **kw):
        kw.setdefault("ranker", keep_order)
        return gateway.request_context(ctx or self.ctx, "which language do I like best for work", MODEL,
                                       engine=engine, **kw)

    def test_no_engine_is_an_error_never_an_empty_answer(self):
        with self.assertRaises(gateway.SearchUnavailable):
            self.ask(None)

    def test_the_package_has_the_contract_shape(self):
        source = {"version": 3, "evidence": [{"id": "7"}], "file_path": "a.md", "heading_path": "Intro"}
        package = self.ask(FakeSearch(Hit("memories:1", row_id="1", source=source)))
        self.assertEqual(package.items[0], {"index": "memories", "id": "1", "version": 3, "text": "Prefers Python",
                                            "score": 0.5, "data_class": 1, "evidence_refs": ["7"],
                                            "source": {"file": "a.md", "heading": "Intro"}})
        self.assertEqual((package.token_estimate, package.omitted), (4, {"count": 0, "reasons": {}}))

    def test_the_budget_cuts_and_says_so(self):
        package = self.ask(FakeSearch(*hits(5, text="x" * 400)), ceiling_tokens=250)  # 100 tokens each
        self.assertEqual((len(package.items), package.omitted), (2, {"count": 3, "reasons": {"budget": 3}}))

    def test_a_buddy_never_gets_private_or_over_ceiling_items(self):
        grant = BuddyGrant(True, 1, ("About me", "Work", "Other"), reads_personal=True)
        engine = FakeSearch(Hit("memories:1"), Hit("memories:2", may_leave=False), Hit("memories:3", data_class=2),
                            *hits(1))
        with grant_is(grant):
            package = self.ask(engine, buddy_ctx(self.anna, grant))
        self.assertEqual([item["id"] for item in package.items], ["", "0"])
        self.assertEqual(package.omitted["reasons"], {"private": 1, "over_ceiling": 1})
        self.assertEqual(engine.calls[0][1].spaces, ("About me", "Work", "Other"))  # the grant travels on
        main = self.ask(FakeSearch(Hit("memories:2", may_leave=False)))
        self.assertEqual(len(main.items), 1)  # the user's own chat sees private_only

    @override_settings(MULTIMODAL_SERVICE_URL="https://ai.example.test", MULTIMODAL_API_KEY="k")
    def test_ranking_sends_no_private_text_and_falls_back_to_search_order(self):
        items = [Hit("memories:1", text="public"), Hit("memories:2", text="SECRET", may_leave=False)]
        with mock.patch.object(ai_service, "_post", return_value={"keys": ["memories:2", "memories:1"]}) as post:
            ordered, fallback = gateway.ai_rank("q", items)
        self.assertNotIn(b"SECRET", post.call_args.args[1])
        self.assertEqual(([item.key for item in ordered], fallback), (["memories:2", "memories:1"], None))
        with mock.patch.object(ai_service, "_post", side_effect=TimeoutError):
            ordered, fallback = gateway.ai_rank("q", items)
        self.assertEqual(([item.key for item in ordered], fallback), (["memories:1", "memories:2"], "unavailable"))

    def test_rights_are_read_again_and_a_removed_member_reads_nothing(self):
        from teams.models import Team, TeamMember

        red = Team.objects.create(name="Red", created_by=self.anna)
        member = TeamMember.objects.create(team=red, user=self.anna, role="lead")
        team_ctx = authz.resolve_org_space(self.anna, red.id)
        member.delete()
        engine = FakeSearch(*hits(3))
        with self.assertRaises(authz.NotFound):
            self.ask(engine, team_ctx)
        self.assertEqual(engine.calls, [])
        self.assertEqual(disclosures().get().payload["refused"], "not_found")
