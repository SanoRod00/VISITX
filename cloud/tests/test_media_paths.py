"""Published media reach phones: this computer's /media/ URLs become paths."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import Media, create_app, relative_media
from tests.test_initial_api import settings
from tests.test_live_path import tour_body
from tests.test_replies import signed_in

TUNNEL = "https://name.ngrok-free.app"


def test_relative_media():
    assert relative_media("https://localhost:8787/media/abc.mp4") == "/media/abc.mp4"
    assert relative_media("http://127.0.0.1:8788/media/mock/audio/x.mp3") == "/media/mock/audio/x.mp3"
    assert relative_media("https://[::1]:8787/media/a.mp4?v=2") == "/media/a.mp4?v=2"
    # Not this computer, or not under /media/: unchanged.
    assert relative_media("https://cdn.example.test/media/a.mp4") == "https://cdn.example.test/media/a.mp4"
    assert relative_media("https://localhost:8787/other/a.mp4") == "https://localhost:8787/other/a.mp4"


def test_media_url_rules():
    assert Media(url="/media/abc.mp4").url == "/media/abc.mp4"
    assert Media(url="https://localhost:8787/media/abc.mp4").url == "/media/abc.mp4"
    for bad in ("/etc/passwd", "//evil.test/media/a.mp4", "ftp://x/media/a.mp4", "media/a.mp4"):
        with pytest.raises(ValidationError):
            Media(url=bad)


def test_phones_get_paths(tmp_path):
    body = tour_body()
    body["stops"][0]["media"]["sign"] = {"url": "https://localhost:8787/media/abc.mp4"}
    body["stops"][1]["media"]["audio"] = {"url": "/media/mock/audio/x.mp3", "bytes": 3}
    config = settings(tmp_path)
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        assert client.put("/api/v1/studio/tours/museum-highlights", json=body,
                          headers=studio).status_code == 200
    with TestClient(create_app(config), base_url=TUNNEL) as phone:
        stops = {s["ref"]: s for s in phone.get("/api/v1/tours/DEMO1").json()["stops"]}
        assert stops["museum-highlights-3"]["media"]["sign"]["url"] == "/media/abc.mp4"
        assert stops["museum-highlights-1"]["media"]["audio"]["url"] == "/media/mock/audio/x.mp3"
        files = phone.get("/api/v1/tours/DEMO1/pack?format=sign").json()["files"]
        assert [f["url"] for f in files] == ["/media/abc.mp4"]
