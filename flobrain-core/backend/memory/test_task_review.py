from hashlib import sha256

from django.test import TestCase

from .models import MemoryNode
from .task_review import Evidence, coverage, review


class ReviewTests(TestCase):
    def setUp(self):
        for key in ("w", "other", "foreign", "src"):
            MemoryNode.objects.create(id=key, owner_id="b" if key == "foreign" else "a",
                                      memory_type="chunk" if key == "src" else "workflow",
                                      content="John: review this")
        src = MemoryNode.objects.get(pk="src")
        self.ref = Evidence("T", "request", "src", src.updated_at.isoformat(),
                            sha256(src.content.encode()).hexdigest(), 6, 12)
        self.args = dict(owner_id="a", query="check this",
                         bindings={"w": "T", "other": "T", "foreign": "X"},
                         evidence=[self.ref, self.ref], can_read=lambda *_: True,
                         expected=["1"], primary={"1": set()}, independent={"1": set()},
                         recall=lambda *_a, **_kw: [("foreign", "", 1), ("other", "", .6), ("w", "", .9)])

    def test_group_by_canonical_identity_and_replay(self):
        before = MemoryNode.objects.count()
        report = review(**self.args)
        self.assertEqual(report, review(**self.args))
        self.assertEqual(MemoryNode.objects.count(), before)
        row, = report["candidates"]
        self.assertEqual((row["task"], row["score"]), ("T", .9))
        evidence, = row["evidence"]
        self.assertEqual(evidence["excerpt"], "review")

    def test_distinct_tasks_stay_separate(self):
        self.args["bindings"]["other"] = "U"
        self.assertEqual([x["task"] for x in review(**self.args)["candidates"]], ["T", "U"])

    def test_revoke(self):
        self.args["can_read"] = lambda t, n: n != "src"
        self.assertFalse(review(**self.args)["candidates"][0]["evidence"])
        self.args["can_read"] = lambda *_: False
        self.assertEqual(review(**self.args)["decision"], "unverified")

    def test_changed_source(self):
        node = MemoryNode.objects.get(pk="src")
        node.content = "changed"
        node.save()
        self.assertFalse(review(**self.args)["candidates"][0]["evidence"])

    def test_exclusion_and_replacement(self):
        MemoryNode.objects.filter(pk="w").update(is_excluded=True)
        MemoryNode.objects.filter(pk="other").update(superseded_by_id="src")
        self.assertFalse(review(**self.args)["candidates"])

    def test_omissions_and_failures(self):
        rows = coverage(["a","b","c","d"], {"a":set(),"b":{"x"},"c":set()},
                        {"a":{"y"},"b":{"z"},"c":set(),"d":set()})
        self.assertEqual(rows["a"]["second_only"], ["y"])
        self.assertEqual(rows["b"]["first_only"], ["x"])
        self.assertEqual(rows["c"]["state"], "checked_empty")
        self.assertEqual(rows["d"]["state"], "incomplete")

    def test_invalid_manifest(self):
        for args in [([], {}, {}), (["a"], {"b":set()}, {}), (["a"], {"a":"bad"}, {})]:
            with self.assertRaises(ValueError):
                coverage(*args)

    def test_bulk_edit_without_timestamp_change(self):
        MemoryNode.objects.filter(pk="src").update(content="John: change this")
        self.assertFalse(review(**self.args)["candidates"][0]["evidence"])

    def test_three_sources_one_task(self):
        for key in ("chat", "email"):
            src = MemoryNode.objects.create(id=key, owner_id="a", content="check")
            self.args["evidence"].append(Evidence("T", "request", key, src.updated_at.isoformat(),
                                                  sha256(src.content.encode()).hexdigest(), 0, 5))
        row, = review(**self.args)["candidates"]
        self.assertEqual(len(row["evidence"]), 3)
