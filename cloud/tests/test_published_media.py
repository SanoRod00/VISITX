"""GET /studio/tours/:ref/media says which published media files exist."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_initial_api import settings
from tests.test_live_path import tour_body
from tests.test_replies import signed_in

OTHER = "00000000-0000-4000-8000-000000000002"


def test_media_exists(tmp_path):
    config = settings(tmp_path)
    (config.media_path / "abc.mp4").write_bytes(b"clip")
    (tmp_path / "secret.txt").write_text("not media")
    body = tour_body()
    body["stops"][0]["media"]["sign"] = {"url": "https://localhost:8787/media/abc.mp4"}
    body["stops"][1]["media"]["sign"] = {"url": "https://localhost:8787/media/missing.mp4"}
    body["stops"][2]["media"]["sign"] = {"url": "https://localhost:8787/media/../secret.txt"}
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        url = "/api/v1/studio/tours/museum-highlights/media"
        assert client.get(url).status_code == 401
        assert client.get(url, headers=studio).status_code == 404   # not published yet
        assert client.put("/api/v1/studio/tours/museum-highlights", json=body,
                          headers=studio).status_code == 200
        got = client.get(url, headers=studio).json()["stops"]
        # tour_body lists stops 3, 1, 2; the cloud keys them by ref.
        assert got["museum-highlights-3"]["sign"] == {
            "url": "/media/abc.mp4", "exists": True}
        assert got["museum-highlights-1"]["sign"]["exists"] is False
        assert got["museum-highlights-2"]["sign"]["exists"] is False      # no ../ escape
        assert got["museum-highlights-1"]["audio"]["exists"] is False      # /media/audio/1.mp3
        # Another business cannot see this tour.
        assert client.get(url, headers=signed_in(client, OTHER)).status_code == 404


def test_external_url_unknown(tmp_path):
    body = tour_body()
    body["stops"][0]["media"]["sign"] = {"url": "https://cdn.example.test/clip.mp4"}
    with TestClient(create_app(settings(tmp_path))) as client:
        studio = signed_in(client)
        client.put("/api/v1/studio/tours/museum-highlights", json=body, headers=studio)
        got = client.get("/api/v1/studio/tours/museum-highlights/media",
                         headers=studio).json()["stops"]
        assert got["museum-highlights-3"]["sign"]["exists"] is None


def test_media_file_says_whether_a_clip_exists_and_its_size(tmp_path):
    config = settings(tmp_path)
    (config.media_path / "abc.mp4").write_bytes(b"clip")
    (tmp_path / "secret.txt").write_text("not media")
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        assert client.get("/api/v1/studio/media/abc.mp4").status_code == 401
        assert client.get("/api/v1/studio/media/abc.mp4", headers=studio).json() == {
            "name": "abc.mp4", "exists": True, "bytes": 4}
        assert client.get("/api/v1/studio/media/none.mp4", headers=studio).json() == {
            "name": "none.mp4", "exists": False, "bytes": 0}
        for bad in ("..secret.txt", ".hidden", "a%20b.mp4", "%2E%2E%2Fsecret.txt"):
            assert client.get(f"/api/v1/studio/media/{bad}", headers=studio).status_code in (404, 422)


def test_visitors_get_the_real_size_of_files_this_cloud_serves(tmp_path):
    config = settings(tmp_path)
    (config.media_path / "abc.mp4").write_bytes(b"0123456789")
    body = tour_body()
    for stop in body["stops"]:
        stop["media"]["sign"] = {"url": "/media/abc.mp4", "bytes": 0}
    body["stops"][0]["media"]["audio"] = {"url": "/media/missing.mp3", "bytes": 7}
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        assert client.put("/api/v1/studio/tours/museum-highlights", json=body,
                          headers=studio).status_code == 200
        stops = client.get("/api/v1/tours/DEMO1").json()["stops"]
        assert all(stop["media"]["sign"]["bytes"] == 10 for stop in stops)
        audio = [stop["media"]["audio"] for stop in stops if stop["media"]["audio"]["url"] == "/media/missing.mp3"]
        assert audio and audio[0]["bytes"] == 7          # not served here: as published
        pack = client.get("/api/v1/tours/DEMO1/pack?format=sign").json()
        assert pack["totalBytes"] == 30
        (config.media_path / "abc.mp4").write_bytes(b"01234")   # compressed after Publish
        assert client.get("/api/v1/tours/DEMO1/pack?format=sign").json()["totalBytes"] == 15
