"""GET /qr.png draws join links only."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_initial_api import settings


def test_join_link_qr(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        got = client.get("/api/v1/qr.png", params={"url": "https://localhost:8787/join/DEMO1"})
        assert got.status_code == 200
        assert got.headers["content-type"] == "image/png"
        assert got.content[:4] == bytes([0x89]) + b"PNG"
        ok = client.get("/api/v1/qr.png",
                        params={"url": "https://x.ngrok.app/join/DEMO1?format=audio"})
        assert ok.status_code == 200
        for good in ["https://x.ngrok-free.dev/visit.html?code=DEMO1",
                     "https://x.ngrok-free.dev/visit.html?code=DEMO1&format=sign"]:
            assert client.get("/api/v1/qr.png", params={"url": good}).status_code == 200
        for bad in ["https://evil.test/phish", "javascript:alert(1)",
                    "https://x.test/visit.html?code=DEMO1&format=audio",
                    "https://x.test/visit.html?code=DEMO1&x=1",
                    "https://x.test/visit.html",
                    "https://localhost:8787/join/DEMO1?format=video",
                    "https://localhost:8787/join/DEMO1&x=1",
                    "https://localhost:8787/join/DEMO1" + chr(10)]:
            assert client.get("/api/v1/qr.png", params={"url": bad}).status_code == 422
