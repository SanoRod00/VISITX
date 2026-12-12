"""The cloud serves the built visit site at /, with the SPA fallback."""

from __future__ import annotations

import dataclasses

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_initial_api import settings


def site_settings(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>VisitX</title>")
    (dist / "assets" / "app-1234.js").write_text("console.log(1)")
    (dist / "sw.js").write_text("// worker")
    (dist / "audio.html").write_text("<!doctype html><title>VisitX audio guide</title>")
    (tmp_path / "secret.txt").write_text("not the site")
    return dataclasses.replace(settings(tmp_path), visit_dist=dist)


def test_spa_fallback(tmp_path):
    with TestClient(create_app(site_settings(tmp_path))) as client:
        for path in ["/", "/join/DEMO1", "/join/DEMO1?format=audio", "/tour/DEMO1/stop/2"]:
            got = client.get(path)
            assert got.status_code == 200, path
            assert "VisitX" in got.text
            assert got.headers["cache-control"] == "no-cache"
        asset = client.get("/assets/app-1234.js")
        assert asset.status_code == 200
        assert asset.headers["content-type"].startswith("text/javascript")
        assert "immutable" in asset.headers["cache-control"]
        assert client.get("/sw.js").headers["cache-control"] == "no-cache"
        # The audio guide's own page, not the SPA fallback.
        audio = client.get("/audio.html?code=DEMO1")
        assert audio.status_code == 200 and "audio guide" in audio.text
        assert audio.headers["content-type"].startswith("text/html")
        assert client.get("/assets/missing.js").status_code == 404
        assert client.get("/../secret.txt").status_code in (200, 404)
        assert "not the site" not in client.get("/..%2Fsecret.txt").text


def test_api_and_media_stay_api(tmp_path):
    with TestClient(create_app(site_settings(tmp_path))) as client:
        assert client.get("/api/v1/health").json() == {"ok": True}
        missing = client.get("/api/v1/nothing-here")
        assert missing.status_code == 404
        assert missing.headers["content-type"].startswith("application/problem+json")
        assert client.get("/media/none.mp4").status_code == 404
        assert client.get("/api/v1/tours/NOPE").status_code == 404


def test_not_built(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        got = client.get("/join/DEMO1")
        assert got.status_code == 404
        assert got.json()["type"].endswith("/visit-not-built")


def test_join_link_opens_the_app_with_the_code(tmp_path):
    with TestClient(create_app(site_settings(tmp_path))) as client:
        got = client.get("/join/gor1", follow_redirects=False)
        assert got.status_code == 302 and got.headers["location"] == "/?code=GOR1"
        got = client.get("/join/DEMO1?format=audio", follow_redirects=False)
        assert got.headers["location"] == "/?code=DEMO1&format=audio"
        got = client.get("/join/DEMO1?format=evil", follow_redirects=False)
        assert got.headers["location"] == "/?code=DEMO1"
        assert client.get("/join/x", follow_redirects=False).status_code == 200   # not a code: the app
