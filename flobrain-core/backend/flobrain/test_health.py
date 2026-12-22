from unittest import mock

from django.test import TestCase, override_settings


class HealthCheckTests(TestCase):
    def test_liveness_ok_with_any_host_header(self):
        # ALB probes send the task's private IP as Host.
        response = self.client.get("/healthz/", HTTP_HOST="10.0.12.34:8000")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response["Cache-Control"], "no-store")

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_liveness_is_not_redirected_to_https(self):
        self.assertEqual(self.client.get("/healthz/", HTTP_HOST="10.0.0.1").status_code, 200)

    def test_readiness_checks_the_database(self):
        self.assertEqual(self.client.get("/readyz/", HTTP_HOST="10.0.0.1").json(), {"status": "ok"})

    def test_readiness_503_when_database_down(self):
        with mock.patch("flobrain.health._database_ok", return_value=False):
            response = self.client.get("/readyz/", HTTP_HOST="10.0.0.1")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_other_paths_still_validate_host(self):
        self.assertEqual(self.client.get("/api/profile/", HTTP_HOST="evil.example").status_code, 400)

    def test_post_is_not_answered(self):
        self.assertNotEqual(self.client.post("/healthz/", HTTP_HOST="localhost").status_code, 200)
