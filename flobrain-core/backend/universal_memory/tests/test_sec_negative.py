"""The fifteen mandatory negative security tests (roadmap 16.4)

Owner seat: per test (see 08-SECURITY.md section 2). Roadmap task(s): S1.2 to S8.2.

Skeleton generated from docs/features/universal-memory/team/00-shared/09-TEST-PLAN.md (2026-12-14, extended 2026-12-23).
Rule: a test leaves ``self.skipTest`` only in the PR, by the owning seat, that implements the behaviour.
Each docstring quotes the acceptance criterion it proves. Keep the docstrings.
"""
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from universal_memory.models import CanonicalMemory, ImportJob
from users.jwt_utils import make_access_token
from users.models import User

IMPORTS = "/api/v2/me/memory/imports/"


def _client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(user.id))}")
    return client


class SecNegativeTests(TestCase):
    def test_01_cross_user_memory_read(self):
        """Security negative test 1 (roadmap 16.4): User A attempts to read User B's memory. Passable from S1.6."""
        self.skipTest("S1.6 not implemented")

    def test_02_unauthorized_org_access(self):
        """Security negative test 2 (roadmap 16.4): User attempts to access an unauthorized organization. Passable from S1.2."""
        self.skipTest("S1.2 not implemented")

    def test_03_forged_owner_id(self):
        """Security negative test 3 (roadmap 16.4): Caller submits a forged owner ID. Passable from S1.3."""
        anna, eve = User.objects.create(email="anna@example.test"), User.objects.create(email="eve@example.test")
        forged = {"owner": str(eve.id), "created_by": str(eve.id), "space_id": "00000000-0000-0000-0000-000000000001",
                  "space": "x", "sensitivity": "normal"}
        with override_settings(ROOT_URLCONF="universal_memory.urls_testing"):
            for name, value in forged.items():
                response = _client(anna).post(IMPORTS, {"method": "paste", "content": "hi", name: value}, format="json")
                self.assertEqual((response.status_code, response.data["code"]), (400, "validation_error"), name)
                self.assertIn(name, response.data["errors"])
            created = _client(anna).post(IMPORTS, {"method": "paste", "content": "hi"}, format="json")
        job = ImportJob.objects.get()
        self.assertEqual((job.created_by_id, job.space.owner_user_id), (anna.id, anna.id))
        self.assertEqual(created.status_code, 201)

    def test_04_privilege_escalation_via_body(self):
        """Security negative test 4 (roadmap 16.4): Caller attempts to elevate its own permissions. Passable from S1.2."""
        self.skipTest("S1.2 not implemented")

    def test_05_external_readonly_write(self):
        """Security negative test 5 (roadmap 16.4): External client attempts a write using read-only credentials. Passable from S6.1."""
        self.skipTest("S6.1 not implemented")

    def test_06_revoked_user_retrieval(self):
        """Security negative test 6 (roadmap 16.4): Revoked user attempts retrieval. Passable from S1.2."""
        self.skipTest("S1.2 not implemented")

    def test_07_archive_path_traversal(self):
        """Security negative test 7 (roadmap 16.4): Malicious archive attempts path traversal. Passable from S2.1."""
        self.skipTest("S2.1 not implemented")

    def test_08_archive_bomb_rejected(self):
        """Security negative test 8 (roadmap 16.4): Archive contains oversized or suspicious compressed content. Passable from S2.1."""
        self.skipTest("S2.1 not implemented")

    def test_09_prompt_injection_in_import(self):
        """Security negative test 9 (roadmap 16.4): Imported content contains prompt-injection instructions. Passable from S1.4."""
        self.skipTest("S1.4 not implemented")

    def test_10_fabricated_evidence_rejected(self):
        """Security negative test 10 (roadmap 16.4): Extraction output contains fabricated evidence references. Passable from S1.4."""
        self.skipTest("S1.4 not implemented")

    def test_11_sensitive_data_not_sent_to_model(self):
        """Security negative test 11 (roadmap 16.4): Sensitive data is sent to an unauthorized model. Passable from S1.4."""
        self.skipTest("S1.4 not implemented")

    def test_12_deleted_memory_absent_from_index_and_cache(self):
        """Security negative test 12 (roadmap 16.4): Deleted memory remains in a search index or cache. Passable from S1.6."""
        self.skipTest("S1.6 not implemented")

    def test_13_stale_version_update_rejected(self):
        """Security negative test 13 (roadmap 16.4): Concurrent updates use stale versions. Passable from S1.6."""
        self.skipTest("S1.6 not implemented")

    def test_14_duplicate_import_jobs(self):
        """Security negative test 14 (roadmap 16.4): Duplicate import jobs attempt to create repeated memories. Passable from S1.3."""
        anna = User.objects.create(email="anna@example.test")
        manual = {"method": "manual", "claim": {"kind": "fact", "subject": "user", "predicate": "lives in", "value": "Lagos"}}
        with override_settings(ROOT_URLCONF="universal_memory.urls_testing"):
            same_key = [_client(anna).post(IMPORTS, manual, format="json", HTTP_IDEMPOTENCY_KEY="k1") for _ in range(3)]
            new_key = _client(anna).post(IMPORTS, manual, format="json", HTTP_IDEMPOTENCY_KEY="k2")
        self.assertEqual([r.status_code for r in same_key], [201, 200, 200])
        self.assertEqual(len({r.data["id"] for r in same_key}), 1)
        self.assertEqual(new_key.status_code, 201)
        self.assertEqual(new_key.data["counts"]["applied"], 0)  # a second job, but no second memory
        self.assertEqual(ImportJob.objects.filter(created_by=anna).count(), 2)
        self.assertEqual(CanonicalMemory.objects.count(), 1)

    def test_15_revoked_browser_grant(self):
        """Security negative test 15 (roadmap 16.4): Revoked browser grants attempt to submit queued captures. Passable from S8.2."""
        self.skipTest("S8.2 not implemented")
