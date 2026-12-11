"""POST /auth/dev-sign-in and the Studio token it mints (docs/SPEC.md)."""

from __future__ import annotations

import base64
import json
import time
from dataclasses import replace

from fastapi.testclient import TestClient

from app.auth import issue_access_token
from app.main import create_app
from tests.test_initial_api import settings

BUSINESS = "6f1c2d3e-4b5a-4c6d-8e7f-9a0b1c2d3e4f"
BODY = {"businessId": BUSINESS, "businessName": "Kigali Heritage Museum",
        "subject": "member-uuid", "name": "Demo Guide", "role": "admin"}


def test_answer_has_the_spec_shape(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        answer = client.post("/api/v1/auth/dev-sign-in", json=BODY)
    assert answer.status_code == 200
    body = answer.json()
    assert set(body) == {"token", "expiresIn", "business", "member"}
    assert body["expiresIn"] == 3600
    assert body["business"] == {"id": BUSINESS, "name": "Kigali Heritage Museum"}
    assert body["member"] == {"name": "Demo Guide", "role": "admin"}
    header, payload, _ = body["token"].split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    assert json.loads(base64.urlsafe_b64decode(header + "=" * (-len(header) % 4)))["alg"] == "HS256"
    assert set(claims) == {"business", "member", "iat", "exp", "typ"}
    assert claims["typ"] == "visitx-access"
    assert claims["business"] == BUSINESS
    assert claims["exp"] - claims["iat"] == 3600


def test_hidden_unless_debug_and_dev_flags(tmp_path):
    for debug, dev in [(False, False), (True, False)]:
        (tmp_path / f"{debug}{dev}").mkdir()
        configured = replace(settings(tmp_path / f"{debug}{dev}"), debug=debug, dev_sign_in=dev)
        with TestClient(create_app(configured)) as client:
            assert client.post("/api/v1/auth/dev-sign-in", json=BODY).status_code == 404


def test_refuses_guests_and_bad_business_ids(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        guest = client.post("/api/v1/auth/dev-sign-in", json=dict(BODY, role="guest"))
        assert guest.status_code == 403
        assert guest.json()["type"].endswith("/guest-refused")
        for bad in ["demo-business", "", "../x", BUSINESS + "0"]:
            refused = client.post("/api/v1/auth/dev-sign-in", json=dict(BODY, businessId=bad))
            assert refused.status_code == 422, bad
            assert "businessId" in refused.json()["detail"]


def test_bad_tokens_are_401(tmp_path):
    configured = settings(tmp_path)
    with TestClient(create_app(configured)) as client:
        token = client.post("/api/v1/auth/dev-sign-in", json=BODY).json()["token"]
        whoami = "/api/v1/studio/whoami"
        assert client.get(whoami, headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert client.get(whoami).status_code == 401
        tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
        assert client.get(whoami, headers={"Authorization": f"Bearer {tampered}"}).status_code == 401
        other_key = replace(configured, visitx_secret="another-secret-with-at-least-thirty-two-chars")
        forged = issue_access_token(other_key, BUSINESS, f"{BUSINESS}:member-uuid")
        assert client.get(whoami, headers={"Authorization": f"Bearer {forged}"}).status_code == 401
        stranger = issue_access_token(configured, BUSINESS, f"{BUSINESS}:nobody")
        assert client.get(whoami, headers={"Authorization": f"Bearer {stranger}"}).status_code == 401


def test_expired_token_is_401(tmp_path, monkeypatch):
    configured = settings(tmp_path)
    with TestClient(create_app(configured)) as client:
        token = client.post("/api/v1/auth/dev-sign-in", json=BODY).json()["token"]
        later = time.time() + 3601
        monkeypatch.setattr(time, "time", lambda: later)
        answer = client.get("/api/v1/studio/whoami", headers={"Authorization": f"Bearer {token}"})
    assert answer.status_code == 401


def test_rate_limited_per_address(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        codes = [client.post("/api/v1/auth/dev-sign-in", json=BODY).status_code
                 for _ in range(121)]
    assert codes[:120] == [200] * 120
    assert codes[120] == 429
