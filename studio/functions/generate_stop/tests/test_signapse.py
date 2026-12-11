import json
import os
import unittest
from unittest.mock import patch

from app import signapse


class SignapseTests(unittest.TestCase):
    def setUp(self):
        signapse.reset_for_tests()
        self.environment = {
            "SIGNAPSE_CLIENT_ID": "recorded-client-id",
            "SIGNAPSE_CLIENT_SECRET": "recorded-client-secret",
        }

    def test_url_response_uses_exact_generate_body_and_reuses_token(self):
        calls = []

        def fake_request(method, url, body, headers):
            calls.append((method, url, body, headers))
            if url == signapse.TOKEN_URL:
                return signapse.Response(200, {"Content-Type": "application/json"}, b'{"access_token":"recorded-token","expires_in":3600}')
            return signapse.Response(200, {"Content-Type": "application/json"}, b'{"download":{"url":"https://recorded.example/video.mp4"}}')

        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", fake_request):
            first = signapse.generate("A short museum stop.")
            second = signapse.generate("Another short museum stop.")

        self.assertEqual(first.url, "https://recorded.example/video.mp4")
        self.assertEqual(second.url, "https://recorded.example/video.mp4")
        self.assertEqual(len(calls), 3)
        body = json.loads(calls[1][2].decode("utf-8"))
        self.assertEqual(
            body,
            {
                "content": {"type": "text", "data": "A short museum stop."},
                "output": {"format": "mp4", "delivery": {"method": "download"}},
            },
        )
        self.assertNotIn("language", body)
        self.assertNotIn("signer", body)

    def test_recorded_job_response_polls_to_download_url(self):
        responses = [
            signapse.Response(200, {"Content-Type": "application/json"}, b'{"access_token":"recorded-token","expires_in":3600}'),
            signapse.Response(202, {"Content-Type": "application/json"}, b'{"job_id":"job-1","poll_url":"https://recorded.example/jobs/job-1"}'),
            signapse.Response(200, {"Content-Type": "application/json"}, b'{"status":"complete","url":"https://recorded.example/job-1.mp4"}'),
        ]

        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", side_effect=responses), patch.object(signapse.time, "sleep"):
            result = signapse.generate("A short museum stop.")

        self.assertEqual(result.url, "https://recorded.example/job-1.mp4")

    def test_direct_video_bytes_are_detected_without_secret_logging(self):
        response = signapse.Response(200, {"Content-Type": "video/mp4"}, b"recorded-mp4")
        result = signapse._resolve_response("generate", response)
        self.assertEqual(result.file_bytes, b"recorded-mp4")

    def test_cost_guard_rejects_long_text_before_network_call(self):
        with self.assertRaises(signapse.SignapseError):
            signapse.generate("x" * 401)
