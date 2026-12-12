"""End to end: sign in, publish, start, cue over SSE, end (docs/SPEC.md).

Runs the real app under uvicorn on a free loopback port, so the SSE stream
is read exactly as a phone reads it.
"""

from __future__ import annotations

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from app.main import create_app
from tests.test_initial_api import settings

PEG = "https://visitx.dev.workpeg.com"


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture()
def server(tmp_path):
    port = free_port()
    config = uvicorn.Config(create_app(settings(tmp_path)), host="127.0.0.1", port=port,
                            log_level="warning")
    running = uvicorn.Server(config)
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not running.started:
        assert time.time() < deadline, "server did not start"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/api/v1"
    running.should_exit = True
    thread.join(timeout=10)


def sign_in(api: str, business: str = "00000000-0000-4000-8000-000000000001") -> dict:
    answer = httpx.post(f"{api}/auth/dev-sign-in", json={
        "businessId": business, "businessName": "Kigali Heritage Museum",
        "subject": "member-1", "name": "Demo Guide", "role": "owner",
    })
    assert answer.status_code == 200, answer.text
    assert answer.json()["expiresIn"] == 3600
    return {"Authorization": f"Bearer {answer.json()['token']}"}


def stop(position: int) -> dict:
    return {
        "ref": f"museum-highlights-{position}", "position": position,
        "title": f"Stop {position}", "text": f"Text {position}",
        "simpleText": "", "markerId": position, "pictureSteps": ["Look"],
        "audioDescription": "",
        "media": {"audio": {"url": f"https://example.test/media/audio/{position}.mp3",
                            "bytes": 1000}},
    }


def tour_body(fingerprint: str = "f1") -> dict:
    return {"title": "Museum highlights", "joinCode": "DEMO1", "signLanguage": "asl",
            "venue": {"ref": "kigali-heritage", "name": "Kigali Heritage Museum"},
            "fingerprint": fingerprint, "stops": [stop(3), stop(1), stop(2)]}


def read_events(api: str, out: list, opened: threading.Event) -> None:
    with httpx.stream("GET", f"{api}/tours/DEMO1/live/stream?format=sign", timeout=30) as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        opened.set()
        event = {}
        for line in response.iter_lines():
            if line.startswith("event: "):
                event["name"] = line[7:]
            elif line.startswith("id: "):
                event["id"] = int(line[4:])
            elif line.startswith("data: "):
                event["data"] = json.loads(line[6:])
            elif line == "" and event:
                out.append(event)
                event = {}


def wait_for(events: list, count: int) -> None:
    deadline = time.time() + 10
    while len(events) < count:
        assert time.time() < deadline, f"only {events}"
        time.sleep(0.02)


def test_publish_start_cue_end(server):
    api = server
    studio = sign_in(api)
    every = []  # every answer, to check no cookie is ever set

    def call(method, path, **kwargs):
        answer = httpx.request(method, f"{api}{path}", **kwargs)
        every.append(answer)
        return answer

    assert call("PUT", "/studio/tours/museum-highlights", json=tour_body()).status_code == 401

    published = call("PUT", "/studio/tours/museum-highlights", json=tour_body(), headers=studio)
    assert published.status_code == 200, published.text
    assert published.json() == {"ref": "museum-highlights", "joinCode": "DEMO1", "stops": 3,
                                "fingerprint": "f1", "unchanged": False}
    again = call("PUT", "/studio/tours/museum-highlights", json=tour_body(), headers=studio)
    assert again.json()["unchanged"] is True

    other = sign_in(api, "00000000-0000-4000-8000-000000000002")
    taken = call("PUT", "/studio/tours/other", json=tour_body(), headers=other)
    assert taken.status_code == 409
    assert taken.json()["type"].endswith("/join-code-taken")

    bad = tour_body("f2")
    bad["stops"][0]["title"] = ""
    refused = call("PUT", "/studio/tours/museum-highlights", json=bad, headers=studio)
    assert refused.status_code == 422
    assert "title" in refused.json()["detail"]

    public = call("GET", "/tours/demo1").json()
    assert [s["position"] for s in public["stops"]] == [1, 2, 3]
    assert public["live"] is None
    assert call("GET", "/tours/DEMO1/pack?format=audio").json()["totalBytes"] == 3000
    assert call("GET", "/tours/DEMO1/live/stream").status_code == 404
    assert call("GET", "/tours/DEMO1/live/state").status_code == 404

    assert call("POST", "/studio/sessions", json={"ref": "session-1", "tourRef": "nope"},
                headers=studio).status_code == 404
    started = call("POST", "/studio/sessions",
                   json={"ref": "session-1", "tourRef": "museum-highlights"}, headers=studio)
    assert started.status_code == 201
    assert started.json() == {"ref": "session-1", "joinCode": "DEMO1", "position": 1}
    # Starting the same ref again (Send again) changes nothing.
    assert call("POST", "/studio/sessions",
                json={"ref": "session-1", "tourRef": "museum-highlights"},
                headers=studio).status_code == 201
    state = call("GET", "/tours/DEMO1/live/state").json()
    assert (state["position"], state["status"], state["seq"]) == (1, "live", 0)

    events: list = []
    opened = threading.Event()
    reader = threading.Thread(target=read_events, args=(api, events, opened), daemon=True)
    reader.start()
    assert opened.wait(10)
    wait_for(events, 1)
    assert events[0]["name"] == "hello"
    assert events[0]["data"]["position"] == 1

    joined = call("GET", "/studio/sessions/session-1/state", headers=studio).json()
    assert joined["joined"] == {"count": 1, "formats": {"sign": 1}}

    cued = call("POST", "/studio/sessions/session-1/cue", json={"position": 2}, headers=studio)
    assert cued.status_code == 200
    assert cued.json()["seq"] == 1
    wait_for(events, 2)
    assert events[1] == {"name": "cue", "id": 1, "data": cued.json()}

    assert call("POST", "/studio/sessions/session-1/cue", json={"position": 9},
                headers=studio).status_code == 422
    assert call("POST", "/studio/sessions/session-1/cue", json={"position": 2},
                headers=other).status_code == 404  # another business cannot see it

    assert call("POST", "/studio/sessions/session-1/alert",
                json={"type": "pause", "message": "Wait here"}, headers=studio).status_code == 204
    wait_for(events, 3)
    assert events[2]["name"] == "alert" and "id" not in events[2]

    assert call("POST", "/studio/sessions/session-1/end", json={},
                headers=studio).status_code == 204
    wait_for(events, 4)
    assert events[3]["name"] == "end" and events[3]["id"] == 2
    reader.join(timeout=10)
    assert not reader.is_alive(), "the stream closes after end"

    ended = call("POST", "/studio/sessions/session-1/cue", json={"position": 1}, headers=studio)
    assert ended.status_code == 409
    assert ended.json()["type"].endswith("/session-ended")
    assert call("GET", "/tours/DEMO1/live/state").status_code == 404

    # A new session continues the tour's seq, so phones see it as newer.
    assert call("POST", "/studio/sessions",
                json={"ref": "session-2", "tourRef": "museum-highlights"},
                headers=studio).status_code == 201
    assert call("GET", "/tours/DEMO1/live/state").json()["seq"] == 3
    assert all("set-cookie" not in answer.headers for answer in every)


def test_cors_only_for_peg_origins_on_studio_routes(server):
    api = server
    preflight = {"Origin": PEG, "Access-Control-Request-Method": "PUT",
                 "Access-Control-Request-Headers": "authorization, content-type"}
    allowed = httpx.options(f"{api}/studio/tours/x", headers=preflight)
    assert allowed.status_code == 204
    assert allowed.headers["access-control-allow-origin"] == PEG
    assert allowed.headers["access-control-allow-credentials"] == "true"

    evil = dict(preflight, Origin="https://evil.workpeg.com")
    assert httpx.options(f"{api}/studio/tours/x", headers=evil).status_code == 403

    signed = httpx.post(f"{api}/auth/dev-sign-in", headers={"Origin": PEG}, json={
        "businessId": "00000000-0000-4000-8000-000000000003", "businessName": "B", "subject": "s", "name": "N", "role": "member"})
    assert signed.headers["access-control-allow-origin"] == PEG

    public = httpx.get(f"{api}/health", headers={"Origin": PEG})
    assert "access-control-allow-origin" not in public.headers
