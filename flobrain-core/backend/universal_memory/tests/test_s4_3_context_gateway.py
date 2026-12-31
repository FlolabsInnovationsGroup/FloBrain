"""Universal Memory tests for S4.3

Owner seat: M3. Roadmap task(s): S4.3.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase

from universal_memory.models import MemoryEvent
from universal_memory.services import authz, gateway
from universal_memory.tests.test_m3_gateway import MODEL, FakeSearch, hits, keep_order
from users.models import User


class S43ContextGatewayTests(TestCase):
    def test_context_request_scoped_bounded_audited(self):
        """S4.3: Every context request produces a scope-checked, bounded, auditable response."""
        anna = User.objects.create(email="anna@example.test")
        ctx = authz.resolve_personal_space(anna)
        engine = FakeSearch(*hits(6, text="y" * 80))  # 20 tokens each
        package = gateway.request_context(ctx, "which language do I like best for work", MODEL, ceiling_tokens=50,
                                          engine=engine, ranker=keep_order)
        self.assertEqual(engine.calls[0][1].user_id, anna.id)  # scope-checked: the search got the caller's rights
        self.assertEqual((len(package.items), package.token_estimate), (2, 40))  # bounded
        event = MemoryEvent.objects.get(event_type="memory.disclosed")  # auditable
        self.assertEqual(event.payload["item_ids"], ["memories:0", "memories:1"])
        self.assertEqual((event.payload["disclosure_id"], event.request_id), (package.disclosure_id, package.request_id))
        self.assertNotIn("y" * 10, str(event.payload))
        with self.assertRaises(authz.ScopeDenied):
            gateway.request_context(authz.AuthContext(**{**ctx.__dict__, "scopes": frozenset({authz.READ})}),
                                    "q", MODEL, engine=engine)
