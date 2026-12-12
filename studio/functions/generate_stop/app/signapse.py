"""Signapse HTTP client used by the VisitX Function and demo-clip script.

Credentials are read only from process environment variables.  This module
never logs a token, client secret, request body, or response body.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


TOKEN_URL = "https://token.api.production.signapsesolutions.com/token"
GENERATE_URL = "https://ai.api.production.signapsesolutions.com/v2/generate"
MAX_TEXT_LENGTH = 400
REQUEST_TIMEOUT_SECONDS = 20
# Downloads of the result (the Location and the video): a slow storage host
# gets 90 s a try, 4 tries with these pauses between, then curl.exe once.
# A download failure never generates again: that would spend credit twice.
DOWNLOAD_TIMEOUT_SECONDS = 90
DOWNLOAD_BACKOFF_SECONDS = (2, 5, 10)
POLL_TIMEOUT_SECONDS = 60
USER_AGENT = "VisitX/1.0"
ERROR_FIELDS = ("error", "error_description", "detail", "message")
MAX_ERROR_LENGTH = 300
REDIRECTS = {301, 302, 303, 307, 308}

_token_value = ""
_token_expires_at = 0.0
_diagnostic_logged: set[str] = set()


class SignapseError(RuntimeError):
    """Signapse did not supply a usable downloadable video URL."""


class SignapseDownloadError(SignapseError):
    """The clip was asked for, but fetching the result failed. Do not
    generate again: fetch again, or give up."""


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


@dataclass(frozen=True)
class Result:
    url: str = ""
    file_bytes: bytes = b""


def _multipart(values: dict[str, str]) -> tuple[bytes, str]:
    # Letters and digits only: email.generator's boundaries are runs of "="
    # sent unquoted, which Signapse's token endpoint refuses with 400.
    boundary = "visitx" + uuid.uuid4().hex
    parts = []
    for name, value in values.items():
        parts.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("ascii"),
                value.encode("utf-8"),
                b"\r\n",
            ]
        )
    parts.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


class _NoRedirect(HTTPRedirectHandler):
    """Hand 3xx answers back instead of following them: urllib would send
    our Authorization header on to the storage host the Location names."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


_opener = build_opener(_NoRedirect)


def urlopen(request: Request, timeout: float):
    return _opener.open(request, timeout=timeout)


def _request(
    method: str, url: str, body: bytes | None, headers: dict[str, str],
    timeout: float = REQUEST_TIMEOUT_SECONDS,
) -> Response:
    """One request. Redirects come back as responses, never followed."""
    headers = {"User-Agent": USER_AGENT, **headers}
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return Response(response.status, dict(response.headers.items()), response.read())
    except HTTPError as error:
        return Response(error.code, dict(error.headers.items()), error.read())


def _request_once_with_network_retry(
    method: str, url: str, body: bytes | None, headers: dict[str, str]
) -> Response:
    for attempt in range(2):
        try:
            return _request(method, url, body, headers)
        except (URLError, socket.timeout, TimeoutError) as error:
            if attempt == 1:
                raise SignapseError(f"Signapse network request failed: {error}") from error
            logging.warning("Signapse network request failed; retrying once: %s", error)
    raise SignapseError("Signapse request did not return a response.")


def _curl_get(url: str) -> Response:
    """The last try of a download: curl.exe (or curl), without
    Authorization, following no redirect itself. Only the host is ever
    logged; the URL goes to curl as an argument, never to a log."""
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise SignapseDownloadError(f"Signapse result download failed from host {_host(url)}; curl is not installed.")
    with tempfile.TemporaryDirectory() as folder:
        body_path = os.path.join(folder, "body")
        head_path = os.path.join(folder, "head")
        try:
            done = subprocess.run(
                [curl, "-sS", "--max-time", str(DOWNLOAD_TIMEOUT_SECONDS), "-A", USER_AGENT,
                 "-D", head_path, "-o", body_path, url],
                capture_output=True, timeout=DOWNLOAD_TIMEOUT_SECONDS + 15, check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise SignapseDownloadError(
                f"Signapse result download failed from host {_host(url)} with curl: {type(error).__name__}") from error
        if done.returncode != 0:
            raise SignapseDownloadError(
                f"Signapse result download failed from host {_host(url)} with curl (exit {done.returncode}).")
        status = 0
        headers: dict[str, str] = {}
        with open(head_path, "rb") as head:
            for raw in head.read().decode("latin-1").splitlines():
                if raw.startswith("HTTP/"):
                    parts = raw.split()
                    status = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
                    headers = {}
                elif ":" in raw:
                    name, value = raw.split(":", 1)
                    headers[name.strip()] = value.strip()
        with open(body_path, "rb") as body:
            return Response(status, headers, body.read())


def _download_get(url: str) -> Response:
    """GET a result URL without Authorization: up to 4 tries of 90 s with
    2, 5 and 10 s between them, then curl. Never generates again."""
    attempts = len(DOWNLOAD_BACKOFF_SECONDS) + 1
    for attempt in range(attempts):
        try:
            return _request("GET", url, None, {}, timeout=DOWNLOAD_TIMEOUT_SECONDS)
        except (URLError, socket.timeout, TimeoutError, ConnectionError) as error:
            reason = getattr(error, "reason", error)
            logging.warning("Signapse result download from host %s failed (try %d of %d): %s",
                            _host(url), attempt + 1, attempts, type(reason).__name__)
            if attempt < len(DOWNLOAD_BACKOFF_SECONDS):
                time.sleep(DOWNLOAD_BACKOFF_SECONDS[attempt])
    logging.warning("Signapse result download from host %s: trying curl", _host(url))
    return _curl_get(url)


def _json(response: Response) -> dict:
    try:
        value = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SignapseError("Signapse returned invalid JSON.") from error
    if not isinstance(value, dict):
        raise SignapseError("Signapse returned JSON that was not an object.")
    return value


def _error_message(response: Response, secrets: tuple[str, ...] = ()) -> str:
    """Signapse's own words from a refused request: only its error,
    error_description, detail or message fields, never request values."""
    try:
        value = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    if not isinstance(value, dict):
        return ""
    words = []
    for field in ERROR_FIELDS:
        item = value.get(field)
        if isinstance(item, str) and item.strip():
            words.append(f"{field}: {item.strip()}")
    text = "; ".join(words)
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[redacted]")
    return text[:MAX_ERROR_LENGTH]


def _failure(what: str, response: Response, secrets: tuple[str, ...] = ()) -> SignapseError:
    message = _error_message(response, secrets)
    suffix = f": {message}" if message else "."
    return SignapseError(f"Signapse {what} failed with status {response.status}{suffix}")


def _header(response: Response, name: str) -> str:
    for key, value in response.headers.items():
        if key.lower() == name.lower():
            return value
    return ""


def _host(url: str) -> str:
    """Only the host of a URL: a signed query string must never be logged."""
    try:
        return urlsplit(url).hostname or "[no host]"
    except ValueError:
        return "[bad url]"


def _safe_headers(headers: dict[str, str]) -> dict[str, str]:
    secret_names = {"authorization", "set-cookie", "cookie", "x-api-key"}
    safe = {}
    for key, value in headers.items():
        if key.lower() in secret_names:
            safe[key] = "[redacted]"
        elif key.lower() in {"location", "content-location"}:
            safe[key] = f"[host {_host(value)}]"
        else:
            safe[key] = value
    return safe


def _log_response_once(label: str, response: Response, body: dict | None) -> None:
    global _diagnostic_logged
    if label in _diagnostic_logged:
        return
    _diagnostic_logged.add(label)
    keys = sorted(body.keys()) if body is not None else []
    logging.info(
        "Signapse first response label=%s status=%s headers=%s json_keys=%s",
        label,
        response.status,
        _safe_headers(response.headers),
        keys,
    )


def _access_token() -> str:
    global _token_expires_at, _token_value
    if _token_value and time.monotonic() < _token_expires_at:
        return _token_value
    client_id = os.getenv("SIGNAPSE_CLIENT_ID", "")
    client_secret = os.getenv("SIGNAPSE_CLIENT_SECRET", "")
    if client_id == "" or client_secret == "":
        raise SignapseError("SIGNAPSE_CLIENT_ID and SIGNAPSE_CLIENT_SECRET are required.")
    body, content_type = _multipart(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        }
    )
    response = _request_once_with_network_retry("POST", TOKEN_URL, body, {"Content-Type": content_type})
    if response.status < 200 or response.status >= 300:
        _log_response_once("token", response, None)
        raise _failure("token request", response, (client_id, client_secret))
    token_response = _json(response)
    _log_response_once("token", response, token_response)
    token = token_response.get("access_token", "")
    if not isinstance(token, str) or token == "":
        raise SignapseError("Signapse token response did not include access_token.")
    expires_in = token_response.get("expires_in", 300)
    if not isinstance(expires_in, int | float):
        expires_in = 300
    _token_value = token
    _token_expires_at = time.monotonic() + max(1, float(expires_in) - 30)
    return token


def _find_url(value: object) -> str:
    if isinstance(value, dict):
        for key in ("download_url", "downloadUrl", "url", "href", "location"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.startswith(("https://", "http://")):
                return candidate
        for child in value.values():
            found = _find_url(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_url(child)
            if found:
                return found
    return ""


def _poll_url(value: dict) -> str:
    direct = value.get("poll_url") or value.get("pollUrl") or value.get("status_url")
    if isinstance(direct, str) and direct.startswith(("https://", "http://")):
        return direct
    job_id = value.get("job_id") or value.get("jobId") or value.get("id")
    template = os.getenv("SIGNAPSE_POLL_URL_TEMPLATE", "")
    if isinstance(job_id, str) and job_id and template:
        return template.replace("{job_id}", job_id)
    return ""


def _is_pending(value: dict) -> bool:
    status = value.get("status", value.get("state", ""))
    return isinstance(status, str) and status.lower() in {"queued", "pending", "processing", "running"}


def _is_failed(value: dict) -> bool:
    status = value.get("status", value.get("state", ""))
    return isinstance(status, str) and status.lower() in {"failed", "error", "cancelled", "canceled"}


def _resolve_response(label: str, response: Response) -> Result | None:
    content_type = _header(response, "Content-Type").lower()
    if response.status in REDIRECTS:
        location = _header(response, "Location")
        _log_response_once(label, response, None)
        if not location.startswith(("https://", "http://")):
            raise SignapseError(f"Signapse {label} redirect had no usable Location.")
        logging.info("Signapse %s redirected to host %s", label, _host(location))
        return _follow_location(location)
    if response.status < 200 or response.status >= 300:
        try:
            _log_response_once(label, response, _json(response))
        except SignapseError:
            _log_response_once(label, response, None)
        raise _failure(f"{label} request", response, (_token_value,))
    if "json" not in content_type:
        _log_response_once(label, response, None)
        return Result(file_bytes=response.body)
    value = _json(response)
    _log_response_once(label, response, value)
    url = _find_url(value)
    if url:
        return Result(url=url)
    if _is_failed(value):
        raise SignapseError("Signapse generation reported a failed job.")
    return None


def _follow_location(location: str) -> Result:
    """Fetch a redirect's Location WITHOUT Authorization. Video: the
    Location is the result (with the bytes already fetched). JSON: treat it
    as a poll answer (status, url fields), polling that Location."""
    deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
    url = location
    hops = 0
    while True:
        response = _download_get(url)
        if response.status in REDIRECTS:
            hops += 1
            if hops > 5:
                raise SignapseError("Signapse result redirected too many times.")
            nxt = _header(response, "Location")
            if not nxt.startswith(("https://", "http://")):
                raise SignapseError("Signapse result redirect had no usable Location.")
            logging.info("Signapse result redirected to host %s", _host(nxt))
            url = nxt
            location = nxt
            continue
        if response.status < 200 or response.status >= 300:
            raise SignapseDownloadError(str(_failure("result request", response)))
        if "json" not in _header(response, "Content-Type").lower():
            return Result(url=location, file_bytes=response.body)
        value = _json(response)
        found = _find_url(value)
        if found:
            return Result(url=found)
        if _is_failed(value):
            raise SignapseError("Signapse generation reported a failed job.")
        if not _is_pending(value):
            raise SignapseError("Signapse returned a job response without a download URL.")
        if time.monotonic() >= deadline:
            raise SignapseError("Signapse generation timed out while polling the job.")
        time.sleep(1)


def generate(text: str) -> Result:
    """Generate a Signapse video and return its URL or direct file bytes.

    A pending job is polled only when the response includes a polling URL or
    ``SIGNAPSE_POLL_URL_TEMPLATE`` is configured for its documented job id.
    """
    if len(text) > MAX_TEXT_LENGTH:
        raise SignapseError(f"Signapse refuses text longer than {MAX_TEXT_LENGTH} characters.")
    token = _access_token()
    payload = {
        "content": {"type": "text", "data": text},
        "output": {"format": "mp4", "delivery": {"method": "download"}},
    }
    response = _request_once_with_network_retry(
        "POST",
        GENERATE_URL,
        json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    result = _resolve_response("generate", response)
    if result is not None:
        return result
    initial = _json(response)
    url = _poll_url(initial)
    if not url:
        raise SignapseError("Signapse returned a job id without a polling URL or configured template.")
    deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(1)
        poll = _request_once_with_network_retry(
            "GET", url, None, {"Authorization": f"Bearer {token}"}
        )
        result = _resolve_response("poll", poll)
        if result is not None:
            return result
        value = _json(poll)
        if not _is_pending(value):
            raise SignapseError("Signapse returned a job response without a download URL.")
    raise SignapseError("Signapse generation timed out while polling the job.")


def download(url: str) -> bytes:
    """Download the temporary Signapse URL for the local demo-clip script.
    Never with Authorization; redirects are followed by hand, a few hops."""
    for _ in range(5):
        response = _download_get(url)
        if response.status in REDIRECTS:
            url = _header(response, "Location")
            if not url.startswith(("https://", "http://")):
                raise SignapseError("Signapse download redirect had no usable Location.")
            continue
        if response.status < 200 or response.status >= 300:
            raise SignapseDownloadError(str(_failure("download", response)))
        return response.body
    raise SignapseError("Signapse download redirected too many times.")


def reset_for_tests() -> None:
    """Reset process caches for recorded-response tests only."""
    global _diagnostic_logged, _token_expires_at, _token_value
    _diagnostic_logged = set()
    _token_expires_at = 0.0
    _token_value = ""
