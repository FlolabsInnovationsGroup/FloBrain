import sys
from types import SimpleNamespace
from unittest.mock import patch

from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from .live_review import review_due, run_one
from .models import MemoryNode, ReviewReceipt
from .task_review import review


def context(node):
    return dict(bindings={"prior": "T"}, can_read=lambda *_: True, evidence=[],
                expected=["cue"], primary={"cue": set()}, independent={"cue": {"request"}})


@override_settings(MEMORY_REVIEW_ENABLED=True, MEMORY_REVIEW_PROVIDER="")
class PipelineTests(TestCase):
    def setUp(self):
        self.node = MemoryNode.objects.create(id="live", owner_id="u", memory_type="workflow",
                                               content="Follow up")
        self.rows = ReviewReceipt.objects.filter(pk="live")

    def test_coalesce_and_update(self):
        self.node.save()
        self.assertEqual(self.rows.count(), 1)
        old = self.rows.get().version
        self.node.content = "revised"
        self.node.save()
        self.assertNotEqual(old, self.rows.get().version)

    def test_rollback(self):
        with transaction.atomic():
            MemoryNode.objects.create(id="new", owner_id="u", memory_type="workflow", content="x")
            transaction.set_rollback(True)
        self.assertEqual(ReviewReceipt.objects.count(), 1)

    def test_recover_bulk_and_foreign_hit_filter(self):
        MemoryNode.objects.bulk_create([
            MemoryNode(id=k, owner_id=o, memory_type="workflow", content="test")
            for k, o in [("prior","u"),("foreign","v")]])
        fake = SimpleNamespace(retrieve_memories=lambda *a, **k: [("prior","",1),("foreign","",1)])
        with patch.dict(sys.modules, {"memory.tier_2": fake}):
            review_due.run()
        self.assertEqual(ReviewReceipt.objects.count(), 3)
        row = self.rows.get()
        self.assertEqual((row.state,row.candidates,row.unresolved), ("awaiting_provider",1,1))
        self.assertFalse(run_one("live"))

    @override_settings(MEMORY_REVIEW_PROVIDER="memory.test_live_review.context")
    def test_review_with_independent_finding(self):
        MemoryNode.objects.create(id="prior", owner_id="u", memory_type="workflow", content="earlier")
        def service(**kwargs):
            return review(**kwargs, recall=lambda *a, **k: [("prior","",1)])
        with patch.dict(sys.modules, {"memory.services": SimpleNamespace(review_task_request=service)}):
            self.assertTrue(run_one("live"))
        row = self.rows.get()
        self.assertEqual((row.state,row.candidates,row.unresolved), ("needs_review",1,1))

    def test_concurrent_revision(self):
        def replace(node):
            self.assertFalse(run_one("live"))
            node.content = "replaced"
            node.save()
            return "needs_review", 10, 1
        with patch("memory.live_review.evaluate", replace):
            self.assertFalse(run_one("live"))
        self.assertEqual(self.rows.get().state, "queued")

    def test_retry_expiry(self):
        with patch("memory.live_review.evaluate", side_effect=ValueError("private")):
            run_one("live")
            self.assertFalse(run_one("live"))
            self.rows.update(due=timezone.now(), state="running")
            run_one("live")
        self.assertEqual(self.rows.get().attempts, 2)

    def test_revocation_and_deletion(self):
        self.node.is_excluded = True
        self.node.save()
        self.assertFalse(self.rows.exists())
        self.node.is_excluded = False
        self.node.save()
        self.node.delete()
        self.assertFalse(self.rows.exists())

    @override_settings(MEMORY_REVIEW_ENABLED=False)
    def test_switch(self):
        review_due.run()
        self.assertEqual(self.rows.get().state, "queued")
