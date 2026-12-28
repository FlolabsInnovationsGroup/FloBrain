import io
import json
import urllib.error
from unittest import mock

from django.core.checks import run_checks
from django.test import SimpleTestCase, TestCase, override_settings

from brain.llm.multimodal_adapter import (
    MultimodalLLMAdapter,
    MultimodalServiceError,
)
from flobrain.outbound import credentials_allowed

MESSAGES = [{"role": "user", "content": "hello"}]


class _FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeRawResponse:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class CredentialsAllowedTests(SimpleTestCase):
    def test_https_and_loopback_are_allowed(self):
        self.assertTrue(credentials_allowed("https://ai.example.com"))
        self.assertTrue(credentials_allowed("http://localhost:8000"))
        self.assertTrue(credentials_allowed("http://127.0.0.1:8000"))
        self.assertTrue(credentials_allowed("http://[::1]:8000"))

    def test_plain_http_to_other_hosts_is_refused(self):
        self.assertFalse(credentials_allowed("http://35.153.90.219:8000"))
        self.assertFalse(credentials_allowed("http://10.0.1.5:8000"))
        self.assertFalse(credentials_allowed("http://localhost.evil.com"))
        self.assertFalse(credentials_allowed("ftp://ai.example.com"))
        self.assertFalse(credentials_allowed(""))

    @override_settings(MULTIMODAL_ALLOW_HTTP=True)
    def test_operator_can_allow_a_private_network(self):
        self.assertTrue(credentials_allowed("http://10.0.1.5:8000"))
        self.assertFalse(credentials_allowed("ftp://10.0.1.5"))


@override_settings(
    USE_CREDENTIALED_LLM=False,
    MULTIMODAL_SERVICE_TIMEOUT=5,
)
class AdapterTransportTests(SimpleTestCase):

    def _generate(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            return_value=_FakeResponse({"result": "hi"}),
        ) as urlopen:
            result = MultimodalLLMAdapter().generate(MESSAGES)

        return result, urlopen

    @override_settings(
        MULTIMODAL_SERVICE_URL="http://35.153.90.219:8000",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_key_is_never_sent_over_public_http(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen"
        ) as urlopen:
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        urlopen.assert_not_called()
        self.assertEqual(context.exception.status_code, 503)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_key_is_sent_over_https(self):
        result, urlopen = self._generate()

        request = urlopen.call_args.args[0]

        self.assertEqual(
            request.full_url,
            "https://ai.example.com/process",
        )
        self.assertEqual(
            request.get_header("Authorization"),
            "Bearer k-123",
        )
        self.assertEqual(result.generated_response, "hi")

    @override_settings(
        MULTIMODAL_SERVICE_URL="http://35.153.90.219:8000",
        MULTIMODAL_API_KEY="",
    )
    def test_without_a_key_raises_503(self):
        with self.assertRaises(MultimodalServiceError) as context:
            MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 503)

    @override_settings(
        MULTIMODAL_SERVICE_URL="",
        MULTIMODAL_API_KEY="",
    )
    def test_missing_service_url_raises_503(self):
        with self.assertRaises(MultimodalServiceError) as context:
            MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 503)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_upstream_http_error_raises_502(self):
        http_error = urllib.error.HTTPError(
            "https://ai.example.com/process",
            401,
            "Unauthorized",
            {},
            io.BytesIO(b"Unauthorized"),
        )

        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            side_effect=http_error,
        ):
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 502)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_unreachable_service_raises_503(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            side_effect=urllib.error.URLError("Connection refused"),
        ):
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 503)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_invalid_json_response_raises_502(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            return_value=_FakeRawResponse(b"not valid json"),
        ):
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 502)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_empty_response_raises_502(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            return_value=_FakeResponse({"result": ""}),
        ):
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 502)

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k-123",
    )
    def test_missing_result_raises_502(self):
        with mock.patch(
            "brain.llm.multimodal_adapter.urllib.request.urlopen",
            return_value=_FakeResponse({"model": "test-model"}),
        ):
            with self.assertRaises(MultimodalServiceError) as context:
                MultimodalLLMAdapter().generate(MESSAGES)

        self.assertEqual(context.exception.status_code, 502)


class TransportCheckTests(TestCase):
    def _ids(self):
        return [m.id for m in run_checks() if m.id == "keys.W002"]

    @override_settings(
        MULTIMODAL_SERVICE_URL="http://35.153.90.219:8000",
        MULTIMODAL_API_KEY="k",
    )
    def test_warns_for_key_over_http(self):
        self.assertEqual(self._ids(), ["keys.W002"])

    @override_settings(
        MULTIMODAL_SERVICE_URL="https://ai.example.com",
        MULTIMODAL_API_KEY="k",
    )
    def test_quiet_for_https(self):
        self.assertEqual(self._ids(), [])

    @override_settings(
        MULTIMODAL_SERVICE_URL="http://35.153.90.219:8000",
        MULTIMODAL_API_KEY="",
    )
    def test_warns_for_public_http_even_without_a_key(self):
        self.assertEqual(self._ids(), ["keys.W002"])

    def _missing_url_ids(self):
        return [m.id for m in run_checks() if m.id == "keys.E003"]

    @override_settings(MULTIMODAL_SERVICE_URL="", DEBUG=False)
    def test_missing_url_is_an_error_outside_debug(self):
        self.assertEqual(self._missing_url_ids(), ["keys.E003"])

    @override_settings(MULTIMODAL_SERVICE_URL="", DEBUG=True)
    def test_missing_url_is_allowed_in_debug(self):
        self.assertEqual(self._missing_url_ids(), [])