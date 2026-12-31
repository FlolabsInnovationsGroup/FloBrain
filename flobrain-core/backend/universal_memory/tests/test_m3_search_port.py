"""M2's hybrid search, as copied into FloBrain (M3, 2026-12-31): it loads and its plain parts behave.

Owner seat: M3 (the copy). The search itself is M2's; its full tests (R5) need M1's index tables.
"""
from datetime import datetime, timezone
from uuid import uuid4

from django.conf import settings
from django.test import SimpleTestCase

from universal_memory.core.access.context import ALL_SCOPES, PERSONAL, AuthContext
from universal_memory.core.search import hybrid


class SearchPortTests(SimpleTestCase):
    def test_codes_become_exact_phrases_and_words_any_of(self):
        self.assertEqual(hybrid.keyword_text("where is ticket E-4471?"), '"E-4471"')
        self.assertEqual(hybrid.keyword_text("which language"), "which OR language")

    def test_rank_merge_adds_one_over_k_plus_rank(self):
        def hit(key, rank):
            return hybrid.Hit(key, "memories", "q", "keyword", rank, 1.0, key)

        merged = hybrid.rrf([[hit("a", 1), hit("b", 2)], [hit("b", 1)]], settings.RETRIEVAL_RRF_K)
        self.assertEqual([item.key for item in merged], ["b", "a"])
        self.assertAlmostEqual(merged[0].score, 1 / 62 + 1 / 61)

    def test_every_index_has_access_conditions_and_an_unknown_one_is_refused(self):
        ctx = AuthContext(uuid4(), uuid4(), PERSONAL, None, None, ALL_SCOPES)
        plan = hybrid.SearchPlan(("memories",), ("q",))
        now = datetime.now(timezone.utc)
        for index in hybrid.TABLES:
            self.assertIn("%(", hybrid.access(index, ctx, plan, now).sql)
        with self.assertRaises(ValueError):
            hybrid.access("everything", ctx, plan, now)

    def test_a_wrong_embedding_is_refused(self):
        with self.assertRaises(ValueError):
            hybrid.vector_literal([0.1] * 10)
