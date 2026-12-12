"""Through a tunnel: the local-only http listener serves the same app as the
Studio's listener, so a cue reaches a phone that streams through the tunnel,
and the visit site, the API and /media all answer on the tunnel's host."""

from __future__ import annotations

import asyncio
import threading
import time

import httpx
import pytest

from app.main import create_app
from app.serve import listeners, run
from tests.test_live_path import free_port, sign_in, tour_body
from tests.test_visit_site import site_settings

TUNNEL = {"Host": "name.ngrok-free.app", "X-Forwarded-Proto": "https",
          "X-Forwarded-For": "203.0.113.5"}


@pytest.fixture()
def ports(tmp_path):
    config = site_settings(tmp_path)
    (config.media_path / "abc.mp4").write_bytes(b"clip")
    studio_port, tunnel_port = free_port(), free_port()
    group = listeners(create_app(config), studio_port, None, None, tunnel_port)
    for server in group:
        server.config.log_level = "warning"
    thread = threading.Thread(target=lambda: asyncio.run(run(group)), daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not all(server.started for server in group):
        assert time.time() < deadline, "listeners did not start"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{studio_port}", f"http://127.0.0.1:{tunnel_port}"
    for server in group:
        server.should_exit = True
    thread.join(timeout=10)


def test_tunnel_listener(ports):
    studio_base, tunnel = ports
    studio = sign_in(f"{studio_base}/api/v1")
    body = tour_body()
    body["stops"][0]["media"]["sign"] = {"url": "https://localhost:8787/media/abc.mp4"}
    assert httpx.put(f"{studio_base}/api/v1/studio/tours/museum-highlights", json=body,
                     headers=studio).status_code == 200

    # The visit site, the API and /media, on the tunnel's host.
    for path in ("/join/DEMO1", "/join/DEMO1?format=audio", "/audio.html?code=DEMO1"):
        got = httpx.get(f"{tunnel}{path}", headers=TUNNEL, follow_redirects=True)  # /join/ goes to /?code=
        assert got.status_code == 200 and "VisitX" in got.text, path
    public = httpx.get(f"{tunnel}/api/v1/tours/DEMO1", headers=TUNNEL).json()
    sign = next(s for s in public["stops"] if s["ref"] == "museum-highlights-3")["media"]["sign"]
    assert sign["url"] == "/media/abc.mp4"                 # resolved by the phone
    assert httpx.get(f"{tunnel}/media/abc.mp4", headers=TUNNEL).content == b"clip"

    # A cue sent on the Studio's listener reaches a stream on the tunnel's.
    assert httpx.post(f"{studio_base}/api/v1/studio/sessions", headers=studio,
                      json={"ref": "session-1", "tourRef": "museum-highlights"}).status_code == 201
    names: list[str] = []
    opened = threading.Event()

    def read() -> None:
        with httpx.stream("GET", f"{tunnel}/api/v1/tours/DEMO1/live/stream",
                          headers=TUNNEL, timeout=20) as response:
            assert response.headers["cache-control"] == "no-cache, no-store, no-transform"
            assert response.headers["x-accel-buffering"] == "no"
            assert "content-encoding" not in response.headers
            opened.set()
            for line in response.iter_lines():
                if line.startswith("event: "):
                    names.append(line[len("event: "):])
                    if names[-1] == "cue":
                        return

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    assert opened.wait(10)
    deadline = time.time() + 10
    while "hello" not in names:
        assert time.time() < deadline
        time.sleep(0.02)
    assert httpx.post(f"{studio_base}/api/v1/studio/sessions/session-1/cue",
                      json={"position": 2}, headers=studio).status_code == 200
    reader.join(timeout=10)
    assert names == ["hello", "cue"]


def test_connection_resets_are_quiet_and_other_errors_are_not():
    from app.serve import quiet_resets

    seen = []

    class Loop:
        def default_exception_handler(self, context):
            seen.append(context["exception"])

    loop = Loop()
    quiet_resets(loop, {"message": "callback", "exception": ConnectionResetError(10054, "reset")})
    quiet_resets(loop, {"message": "callback", "exception": ConnectionAbortedError()})
    other = RuntimeError("real problem")
    quiet_resets(loop, {"message": "callback", "exception": other})
    assert seen == [other]
