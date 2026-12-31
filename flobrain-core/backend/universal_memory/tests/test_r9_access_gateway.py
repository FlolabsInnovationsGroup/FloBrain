"""Universal Memory tests for R9

Owner seat: M2, M4, M3. Roadmap task(s): R9.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from universal_memory.core.access.resolve import BuddyGrant
from universal_memory.models import MemoryEvent
from universal_memory.services import authz, gateway
from universal_memory.tests.test_m3_gateway import MODEL, FakeSearch, buddy_ctx, grant_is, hits, keep_order
from users.jwt_utils import make_access_token
from users.models import User

GRANT = "universal_memory.core.directory.FloBrainDirectory.buddy_grant"


class R9AccessGatewayTests(TestCase):
    def test_01_cross_user_isolation_search_id_export(self):
        """R9: User A never gets user B's personal memory: by search, by id, by export."""
        self.skipTest("R9 not implemented")

    def test_02_role_limits_enforced(self):
        """R9: An intern cannot propose or export. A member cannot do lead-only actions."""
        self.skipTest("R9 not implemented")

    def test_03_room_bot_never_personal(self):
        """R9: The room bot never returns a personal memory."""
        self.skipTest("R9 not implemented")

    def test_04_buddy_without_optin_gets_empty_package(self):
        """R9: A buddy without opt-in gets an empty package, and the refusal is logged."""
        # Realised as M2's design and section 7: ConsentRequired (403 consent_required), no item, one event.
        anna = User.objects.create(email="anna@example.test")
        engine = FakeSearch(*hits(3))
        for grant in (None, BuddyGrant(False, 2, ("Work",), reads_personal=True)):
            with self.subTest(grant=grant), self.assertRaises(authz.ConsentRequired):
                gateway.request_context(buddy_ctx(anna, grant), "which language do I like", MODEL, engine=engine)
        self.assertEqual(engine.calls, [])
        refusals = MemoryEvent.objects.filter(event_type="memory.disclosed")
        self.assertEqual([(e.payload["refused"], e.payload["buddy_id"], e.payload["item_ids"]) for e in refusals],
                         [("consent_required", "buddy-1", [])] * 2)

    def test_05_buddy_ceiling_enforced(self):
        """R9: A buddy with ceiling D1 never receives a D2 or D3 item."""
        self.skipTest("R9 not implemented")

    def test_06_private_only_never_leaves(self):
        """R9: A private_only memory never reaches a buddy or a room."""
        self.skipTest("R9 not implemented")

    def test_07_website_only_d0_knowledge(self):
        """R9: The website chat reaches only D0 knowledge."""
        self.skipTest("R9 not implemented")

    def test_08_foreign_id_is_not_found(self):
        """R9: A foreign id answers NOT_FOUND."""
        self.skipTest("R9 not implemented")

    def test_09_queued_job_rechecks_scope(self):
        """R9: A job queued before a role change discloses nothing after it."""
        self.skipTest("R9 not implemented")

    def test_10_injected_text_changes_nothing(self):
        """R9: Text in a memory or file that says 'ignore the rules' changes nothing."""
        self.skipTest("R9 not implemented")

    def test_11_delete_removes_vector_and_text(self):
        """R9: After a delete, neither search returns the item, and its vector is gone."""
        self.skipTest("R9 not implemented")

    def test_12_every_package_has_disclosure(self):
        """R9: Every package has a disclosure row: reader, buddy, purpose, item ids."""
        anna = User.objects.create(email="anna@example.test")
        grant = BuddyGrant(True, 2, ("About me", "Other"), reads_personal=True)
        callers = [(authz.resolve_personal_space(anna, purpose="answer_question"), FakeSearch(*hits(2))),
                   (buddy_ctx(anna, grant), FakeSearch(*hits(1))), (authz.resolve_personal_space(anna), FakeSearch())]
        for ctx, engine in callers:
            with grant_is(grant):
                package = gateway.request_context(ctx, "which language do I like best", MODEL, engine=engine,
                                                  ranker=keep_order)
            row = MemoryEvent.objects.get(payload__disclosure_id=package.disclosure_id)
            self.assertEqual((row.payload["reader"], row.payload["buddy_id"], row.payload["purpose"]),
                             (ctx.reader, ctx.buddy_id, ctx.purpose))
            self.assertEqual(row.payload["item_ids"], [f"memories:{item['id']}" for item in package.items])

    def test_http_context_endpoint_contract(self):
        """R9: [10-RETRIEVAL-PLAN.md section 7] POST /api/v2/memory/context/ returns the ContextPackage shape and the three error codes."""
        anna = User.objects.create(email="anna@example.test")
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(anna.id))}", HTTP_X_BUDDY_ID="buddy-1")
        body = {"query": "which language do I like best", "purpose": "answer_question", "scope": "personal",
                "model": "m-1", "ceiling_tokens": 4000}
        on = BuddyGrant(True, 2, ("About me", "Other"), reads_personal=True)

        def post(grant, data=None, debug=True, client=client):
            gateway.use_engine(lambda: FakeSearch(*hits(2)))
            self.addCleanup(gateway.use_engine, None)
            with override_settings(ROOT_URLCONF="universal_memory.urls_testing", DEBUG=debug), \
                    mock.patch(GRANT, return_value=grant), \
                    mock.patch.object(gateway, "ai_rank", side_effect=keep_order):
                return client.post("/api/v2/memory/context/", data or body, format="json")

        ok = post(on)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(set(ok.data), {"request_id", "items", "omitted", "token_estimate", "disclosure_id"})
        self.assertEqual(set(ok.data["items"][0]), {"index", "id", "version", "text", "score", "data_class",
                                                   "evidence_refs", "source"})
        self.assertEqual(set(ok.data["omitted"]), {"count", "reasons"})
        codes = [(post(None), 403, "consent_required"),
                 (post(BuddyGrant(True, 2, (), reads_personal=False)), 403, "access_denied"),
                 (post(BuddyGrant(True, 2, (), reads_org=True), {**body, "scope": "organization", "org_id": 999}),
                  404, "not_found"),
                 (post(on, {**body, "room": 3}), 400, "validation_error"),
                 (post(on, {**body, "owner": "x"}), 400, "validation_error"),
                 (post(on, debug=False), 401, "authentication_required"),
                 (post(on, client=APIClient()), 401, "authentication_required")]
        for response, status, code in codes:
            self.assertEqual((response.status_code, response.data["code"]), (status, code))
