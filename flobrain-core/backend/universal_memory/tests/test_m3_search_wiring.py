"""M3 wiring of M2's search (PR 4c): the space filter on M1's tables, the engine, the switch.

Owner seat: M3. The filter test runs real SQL on the test database (SQLite here, Postgres in the container run).
"""
from django.test import TestCase, override_settings

from universal_memory.core.access import filters
from universal_memory.core.access.resolve import BuddyGrant
from universal_memory.core.django_db import DjangoDatabase
from universal_memory.retrieval import engine, router
from universal_memory.services import authz, gateway, review
from universal_memory.tests.test_m3_gateway import buddy_ctx
from universal_memory.tests.test_s1_5_candidate_review import make_review
from users.models import User


class RecordingDatabase:
    def __init__(self):
        self.sql = []

    def query(self, sql, params):
        self.sql.append((sql, params))
        return []


class SpaceFilterTests(TestCase):
    def setUp(self):
        self.anna = User.objects.create(email="anna@example.test")
        self.ctx = authz.resolve_personal_space(self.anna)
        _, (work, home, money) = make_review(self.ctx, ("A", "B", "C"))
        review.approve(self.ctx, work.id, actor_id=self.anna.id)  # filed under Work
        review.approve(self.ctx, home.id, actor_id=self.anna.id, edits={"category": "Home"})
        review.approve(self.ctx, money.id, actor_id=self.anna.id, edits={"category": "Money"})
        eve = User.objects.create(email="eve@example.test")
        eve_ctx = authz.resolve_personal_space(eve)
        _, (eves,) = make_review(eve_ctx, ("E",))
        review.approve(eve_ctx, eves.id, actor_id=eve.id)  # Eve's own "Work"

    def values(self, ctx, spaces):
        where = filters.memories(ctx, spaces)
        return {row["value"] for row in DjangoDatabase().query(f"SELECT value FROM um_memories WHERE {where.sql}",
                                                                where.params)}

    def test_spaces_narrow_by_name_in_any_case_within_the_callers_own_space(self):
        self.assertEqual(self.values(self.ctx, ("work", "HOME")), {"A", "B"})
        self.assertEqual(self.values(self.ctx, None), {"A", "B", "C"})
        self.assertEqual(self.values(self.ctx, ()), set())
        self.assertEqual(self.values(self.ctx, ("Garden",)), set())

    def test_a_buddy_gets_only_the_spaces_it_was_granted(self):
        ctx = buddy_ctx(self.anna, BuddyGrant(True, 2, ("Work",), reads_personal=True))
        self.assertEqual(self.values(ctx, ("Work", "Home")), {"A"})
        self.assertEqual(self.values(ctx, None), {"A"})

    def test_a_renamed_space_keeps_its_memories(self):
        from universal_memory.services import categories

        work = categories.list_spaces(self.ctx).get(name="Work")
        categories.rename(self.ctx, work.id, name="Startup")
        self.assertEqual(self.values(self.ctx, ("Startup",)), {"A"})


class EngineTests(TestCase):
    def setUp(self):
        self.ctx = authz.resolve_personal_space(User.objects.create(email="anna@example.test"))

    def test_the_router_plan_reaches_m2s_search_with_its_rules_in_the_sql(self):
        db = RecordingDatabase()
        plan = router.route(self.ctx, "How much was the electricity bill last winter, roughly?")
        plan = router.RoutePlan(**{**plan.__dict__, "chat_id": 7})
        self.assertEqual(engine.HybridEngine(db, embedder=lambda texts: []).find(plan, self.ctx), [])
        memory_sql = [sql for sql, _ in db.sql if "FROM um_memories" in sql]
        self.assertTrue(memory_sql and all("um_memory_categories" in sql for sql in memory_sql))
        history = [params for sql, params in db.sql if "FROM rt_history_chunks" in sql]
        self.assertTrue(history and all(params["chat_id"] == 7 for params in history))
        self.assertFalse([sql for sql, _ in db.sql if "<=>" in sql])  # no vectors: keywords only

    def test_the_switch(self):
        with self.assertRaises(gateway.SearchUnavailable):
            gateway.default_engine()
        with override_settings(RETRIEVAL_V2=True):
            self.assertIsInstance(gateway.default_engine(), engine.HybridEngine)

    def test_m2s_numbers_come_from_flobrains_settings(self):
        with override_settings(RETRIEVAL_K_PER_SEARCH=7, RETRIEVAL_MAX_QUERIES=2):
            numbers = engine.memory_settings()
        self.assertEqual((numbers.search_k, numbers.search_max_queries, numbers.search_rrf_k), (7, 2, 60))
