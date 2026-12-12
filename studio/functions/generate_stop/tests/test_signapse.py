import json
import os
import re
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

        def fake_request(method, url, body, headers, timeout=None):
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

    def test_multipart_boundary_is_letters_and_digits(self):
        body, content_type = signapse._multipart({"grant_type": "client_credentials"})
        match = re.fullmatch(r"multipart/form-data; boundary=([A-Za-z0-9]+)", content_type)
        self.assertIsNotNone(match, content_type)
        boundary = match.group(1)
        line_end = bytes([13, 10])
        self.assertTrue(body.startswith(b"--" + boundary.encode("ascii") + line_end))
        self.assertTrue(body.endswith(b"--" + boundary.encode("ascii") + b"--" + line_end))
        _, other = signapse._multipart({"grant_type": "client_credentials"})
        self.assertNotEqual(content_type, other)

    def test_requests_send_a_user_agent(self):
        seen = {}

        class FakeResponse:
            status = 200
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b"{}"

        def fake_urlopen(request, timeout):
            seen.update({name.lower(): value for name, value in request.header_items()})
            return FakeResponse()

        with patch.object(signapse, "urlopen", fake_urlopen):
            signapse._request("GET", "https://recorded.example/", None, {})
        self.assertEqual(seen["user-agent"], "VisitX/1.0")

    def test_token_refusal_carries_only_signapse_error_fields(self):
        refused = signapse.Response(
            400,
            {"Content-Type": "application/json"},
            json.dumps({
                "error": "invalid_request",
                "error_description": "bad client recorded-client-secret",
                "client_id": "recorded-client-id",
                "trace": "internal",
            }).encode("utf-8"),
        )
        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", return_value=refused):
            with self.assertRaises(signapse.SignapseError) as caught:
                signapse.generate("A short museum stop.")
        message = str(caught.exception)
        self.assertIn("status 400", message)
        self.assertIn("error: invalid_request", message)
        self.assertNotIn("recorded-client-secret", message)
        self.assertNotIn("recorded-client-id", message)
        self.assertNotIn("internal", message)

    def test_refusal_without_json_still_names_the_status(self):
        refused = signapse.Response(502, {"Content-Type": "text/html"}, b"<html>bad gateway</html>")
        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", return_value=refused):
            with self.assertRaises(signapse.SignapseError) as caught:
                signapse.generate("A short museum stop.")
        self.assertEqual(str(caught.exception), "Signapse token request failed with status 502.")

    def test_generate_303_gives_the_location_without_sending_authorization_there(self):
        location = "https://storage.example/videos/clip.mp4?X-Signature=secret-signature"
        calls = []

        def fake_request(method, url, body, headers, timeout=None):
            calls.append((method, url, dict(headers)))
            if url == signapse.TOKEN_URL:
                return signapse.Response(200, {"Content-Type": "application/json"}, b'{"access_token":"recorded-token","expires_in":3600}')
            if url == signapse.GENERATE_URL:
                return signapse.Response(303, {"Location": location}, b"")
            return signapse.Response(200, {"Content-Type": "video/mp4"}, b"recorded-mp4")

        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", fake_request), \
                self.assertLogs(level="INFO") as logs:
            result = signapse.generate("A short museum stop.")

        self.assertEqual(result.url, location)
        self.assertEqual(result.file_bytes, b"recorded-mp4")
        self.assertEqual(calls[1][2]["Authorization"], "Bearer recorded-token")
        fetched = [call for call in calls if call[1] == location]
        self.assertEqual(len(fetched), 1)
        self.assertNotIn("Authorization", fetched[0][2])
        logged = "\n".join(logs.output)
        self.assertIn("storage.example", logged)
        self.assertNotIn("secret-signature", logged)
        self.assertNotIn("/videos/clip.mp4", logged)

    def test_location_answering_json_is_polled_without_authorization(self):
        location = "https://storage.example/jobs/1?sig=abc"
        answers = iter([
            signapse.Response(200, {"Content-Type": "application/json"}, b'{"status":"processing"}'),
            signapse.Response(200, {"Content-Type": "application/json"}, b'{"status":"complete","url":"https://storage.example/v.mp4"}'),
        ])
        seen = []

        def fake_request(method, url, body, headers, timeout=None):
            seen.append(dict(headers))
            return next(answers)

        with patch.object(signapse, "_request", fake_request), patch.object(signapse.time, "sleep"):
            result = signapse._resolve_response("generate", signapse.Response(303, {"location": location}, b""))
        self.assertEqual(result.url, "https://storage.example/v.mp4")
        self.assertTrue(all("Authorization" not in headers for headers in seen))

    def test_download_sends_no_authorization_header(self):
        sent = []

        class FakeResponse:
            status = 200
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b"video"

        def fake_urlopen(request, timeout):
            sent.append({name.lower(): value for name, value in request.header_items()})
            return FakeResponse()

        signapse._token_value = "recorded-token"  # a cached token must not leak into downloads
        with patch.object(signapse, "urlopen", fake_urlopen):
            self.assertEqual(signapse.download("https://storage.example/v.mp4"), b"video")
        self.assertEqual(len(sent), 1)
        self.assertNotIn("authorization", sent[0])

    def test_download_retries_with_backoff_then_curl_and_never_regenerates(self):
        location = "https://storage.example/videos/clip.mp4?X-Signature=secret-signature"
        calls = []

        def fake_request(method, url, body, headers, timeout=None):
            calls.append((method, url, timeout))
            if url == signapse.TOKEN_URL:
                return signapse.Response(200, {"Content-Type": "application/json"}, b'{"access_token":"recorded-token","expires_in":3600}')
            if url == signapse.GENERATE_URL:
                return signapse.Response(303, {"Location": location}, b"")
            raise signapse.URLError(TimeoutError("handshake timed out"))

        curl_urls = []

        def fake_curl(url):
            curl_urls.append(url)
            return signapse.Response(200, {"Content-Type": "video/mp4"}, b"curl-mp4")

        with patch.dict(os.environ, self.environment, clear=False), patch.object(signapse, "_request", fake_request), \
                patch.object(signapse, "_curl_get", fake_curl), patch.object(signapse.time, "sleep") as sleep, \
                self.assertLogs(level="WARNING") as logs:
            result = signapse.generate("A short museum stop.")

        self.assertEqual(result.file_bytes, b"curl-mp4")
        self.assertEqual(len([c for c in calls if c[1] == signapse.GENERATE_URL]), 1)
        downloads = [c for c in calls if c[1] == location]
        self.assertEqual(len(downloads), 4)
        self.assertTrue(all(c[2] == signapse.DOWNLOAD_TIMEOUT_SECONDS for c in downloads))
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [2, 5, 10])
        self.assertEqual(curl_urls, [location])
        logged = "\n".join(logs.output)
        self.assertIn("storage.example", logged)
        self.assertNotIn("secret-signature", logged)
        self.assertNotIn("/videos/clip.mp4", logged)

    def test_download_failure_is_a_download_error_without_the_url(self):
        location = "https://storage.example/v.mp4?sig=secret-signature"

        def fake_request(method, url, body, headers, timeout=None):
            raise signapse.URLError(TimeoutError("timed out"))

        def fake_curl(url):
            raise signapse.SignapseDownloadError(f"Signapse result download failed from host {signapse._host(url)} with curl (exit 28).")

        with patch.object(signapse, "_request", fake_request), patch.object(signapse, "_curl_get", fake_curl), \
                patch.object(signapse.time, "sleep"), self.assertLogs(level="WARNING"):
            with self.assertRaises(signapse.SignapseDownloadError) as caught:
                signapse.download(location)
        self.assertNotIn("secret-signature", str(caught.exception))
        self.assertIn("storage.example", str(caught.exception))

    def test_curl_fallback_sends_no_authorization(self):
        seen = []

        class Done:
            returncode = 0

        def fake_run(args, **kwargs):
            seen.append(args)
            head = args[args.index("-D") + 1]
            out = args[args.index("-o") + 1]
            with open(head, "wb") as f:
                f.write(b"HTTP/1.1 200 OK\r\nContent-Type: video/mp4\r\n\r\n")
            with open(out, "wb") as f:
                f.write(b"curl-bytes")
            return Done()

        signapse._token_value = "recorded-token"
        with patch.object(signapse.shutil, "which", lambda name: "curl.exe"), \
                patch.object(signapse.subprocess, "run", fake_run):
            response = signapse._curl_get("https://storage.example/v.mp4")
        self.assertEqual((response.status, response.body), (200, b"curl-bytes"))
        self.assertEqual(response.headers["Content-Type"], "video/mp4")
        joined = " ".join(seen[0])
        self.assertNotIn("Authorization", joined)
        self.assertNotIn("recorded-token", joined)
        self.assertNotIn("-L", seen[0])

    def test_redirects_are_not_followed_by_urllib(self):
        handlers = [type(handler).__name__ for handler in signapse._opener.handlers]
        self.assertIn("_NoRedirect", handlers)
        self.assertNotIn("HTTPRedirectHandler", handlers)
