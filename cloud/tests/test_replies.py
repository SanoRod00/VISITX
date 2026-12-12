"""Replies: a phone sends, the Studio collects (leased), then acknowledges."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_initial_api import settings
from tests.test_live_path import tour_body

BUSINESS = "00000000-0000-4000-8000-000000000001"
VISITOR = "visitor-0001"


def signed_in(client, business=BUSINESS):
    token = client.post("/api/v1/auth/dev-sign-in", json={
        "businessId": business, "businessName": "Museum", "subject": "m",
        "name": "Guide", "role": "owner"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def live_tour(client, studio):
    assert client.put("/api/v1/studio/tours/museum-highlights", json=tour_body(),
                      headers=studio).status_code == 200
    assert client.post("/api/v1/studio/sessions",
                       json={"ref": "session-1", "tourRef": "museum-highlights"},
                       headers=studio).status_code == 201


def reply(client, body, key=None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post("/api/v1/tours/DEMO1/live/replies", json=body, headers=headers)


def test_send_collect_ack(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        studio = signed_in(client)
        assert reply(client, {"visitorId": VISITOR, "cardId": "yes"}).status_code == 404
        live_tour(client, studio)

        first = reply(client, {"visitorId": VISITOR, "cardId": "repeat"}, key="k1")
        assert first.status_code == 202
        again = reply(client, {"visitorId": VISITOR, "cardId": "repeat"}, key="k1")
        assert again.json()["id"] == first.json()["id"]  # a retried send is one reply
        assert reply(client, {"visitorId": VISITOR, "text": "Where is the cafe?"},
                     key="k2").status_code == 202

        assert client.get("/api/v1/studio/replies").status_code == 401
        got = client.get("/api/v1/studio/replies?limit=100", headers=studio).json()["replies"]
        assert [r["cardId"] for r in got] == ["repeat", None]
        assert got[1]["text"] == "Where is the cafe?"
        assert set(got[0]) == {"id", "sessionRef", "visitorId", "cardId", "text", "createdAt"}
        assert got[0]["sessionRef"] == "session-1"
        assert got[0]["createdAt"].endswith("Z")

        # Leased: a second collect within 120 s gets nothing.
        assert client.get("/api/v1/studio/replies", headers=studio).json()["replies"] == []
        # Another business sees none and cannot delete them.
        other = signed_in(client, "00000000-0000-4000-8000-000000000002")
        assert client.post("/api/v1/studio/replies/ack", json={"ids": [got[0]["id"]]},
                           headers=other).json() == {"deleted": 0}

        acked = client.post("/api/v1/studio/replies/ack",
                            json={"ids": [r["id"] for r in got]}, headers=studio)
        assert acked.json() == {"deleted": 2}
        assert client.post("/api/v1/studio/replies/ack", json={"ids": [got[0]["id"]]},
                           headers=studio).json() == {"deleted": 0}


def test_expired_lease_is_collected_again(tmp_path):
    configured = settings(tmp_path)
    app = create_app(configured)
    with TestClient(app) as client:
        studio = signed_in(client)
        live_tour(client, studio)
        reply(client, {"visitorId": VISITOR, "cardId": "help"})
        first = client.get("/api/v1/studio/replies", headers=studio).json()["replies"]
        past = (datetime.now(timezone.utc) - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with app.state.database.connection() as connection:
            connection.execute("UPDATE replies SET leased_until = ?", (past,))
        second = client.get("/api/v1/studio/replies", headers=studio).json()["replies"]
        assert [r["id"] for r in second] == [r["id"] for r in first]


def test_refusals(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        live_tour(client, signed_in(client))
        assert reply(client, {"visitorId": VISITOR, "cardId": "dance"}).json()["type"] \
            .endswith("/card-unknown")
        assert reply(client, {"visitorId": VISITOR, "text": "x" * 281}).status_code == 422
        assert reply(client, {"visitorId": VISITOR}).status_code == 422
        assert reply(client, {"visitorId": VISITOR, "cardId": "yes", "text": "hi"}) \
            .status_code == 422
        assert reply(client, {"visitorId": "bad id!", "cardId": "yes"}).status_code == 422
        bot = reply(client, {"visitorId": VISITOR, "cardId": "yes", "website": "spam"})
        assert bot.status_code == 202


def test_honeypot_is_dropped_and_rate_limit(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        studio = signed_in(client)
        live_tour(client, studio)
        reply(client, {"visitorId": VISITOR, "cardId": "yes", "website": "spam"})
        assert client.get("/api/v1/studio/replies", headers=studio).json()["replies"] == []
        codes = [reply(client, {"visitorId": VISITOR, "cardId": "yes"}).status_code
                 for _ in range(30)]
        assert codes[-1] == 429  # the honeypot send counted as one of the 30
        assert codes[:29] == [202] * 29


def test_help_moving_card(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        live_tour(client, signed_in(client))
        assert reply(client, {"visitorId": VISITOR, "cardId": "help-moving"}).status_code == 202
        for card in ("describe-again", "can-touch"):
            assert reply(client, {"visitorId": VISITOR, "cardId": card}).status_code == 202
        assert reply(client, {"visitorId": VISITOR, "cardId": "help-running"}).status_code == 422


def test_every_pwa_card_and_the_old_write_id(tmp_path):
    """Teta's ReplyScreen cards, the audio guide's and visit.html's are all
    accepted; the old "write" id is stored as "write-down"."""
    pwa = ["yes", "no", "repeat", "write-down", "need-break", "toilet", "question", "help"]
    audio = ["describe-again", "help-moving", "can-touch"]
    with TestClient(create_app(settings(tmp_path))) as client:
        studio = signed_in(client)
        live_tour(client, studio)
        for card in pwa + audio + ["write"]:
            assert reply(client, {"visitorId": VISITOR, "cardId": card}).status_code == 202, card
        assert reply(client, {"visitorId": VISITOR, "text": "How long is the walk?"}).status_code == 202
        got = client.get("/api/v1/studio/replies?limit=100", headers=studio).json()["replies"]
        cards = [r["cardId"] for r in got]
        assert cards[:-1] == pwa + audio + ["write-down"]
        assert got[-1]["cardId"] is None and got[-1]["text"] == "How long is the walk?"
        assert "write" not in cards
