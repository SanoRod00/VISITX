"""A tour's optional "Know before you go" travels from Publish to phones."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.database import Database
from tests.test_initial_api import settings
from tests.test_live_path import tour_body
from tests.test_replies import signed_in
from app.main import create_app

INFO = {
    "quietSpace": "The bench behind the hut. CHECK: ask the rangers.",
    "areas": [
        {"name": "Briefing hut", "photo": "https://localhost:8787/media/gor1-picture-s1.svg",
         "description": "Outdoors, under a roof.", "loud": 2, "bright": 2, "busy": 3},
        {"name": "Forest walk", "photo": "", "description": "A muddy path.",
         "loud": 1, "bright": 1, "busy": 2},
    ],
}


def publish(client: TestClient, studio: dict, body: dict):
    return client.put("/api/v1/studio/tours/museum-highlights", json=body, headers=studio)


def test_visit_info_reaches_phones(tmp_path):
    config = settings(tmp_path)
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        body = tour_body()
        body["visitInfo"] = json.dumps(INFO)          # as the Studio sends the column
        assert publish(client, studio, body).status_code == 200
        info = client.get("/api/v1/tours/DEMO1").json()["visitInfo"]
        assert info["quietSpace"] == "The bench behind the hut."   # CHECK: dropped
        assert info["areas"][0]["photo"] == "/media/gor1-picture-s1.svg"
        assert [a["busy"] for a in info["areas"]] == [3, 2]

        body = tour_body("f2")
        body["visitInfo"] = ""                        # a blank column: none
        assert publish(client, studio, body).status_code == 200
        assert client.get("/api/v1/tours/DEMO1").json()["visitInfo"] is None


def test_visit_info_refused_when_wrong(tmp_path):
    config = settings(tmp_path)
    with TestClient(create_app(config)) as client:
        studio = signed_in(client)
        for bad in ("{not json", {"areas": [{"name": "Hut", "loud": 4, "bright": 1, "busy": 1}]},
                    {"areas": [{"name": "Hut", "photo": "javascript:x", "loud": 1,
                                "bright": 1, "busy": 1}]}):
            body = tour_body()
            body["visitInfo"] = bad
            answer = publish(client, studio, body)
            assert answer.status_code == 422, answer.text


def test_older_database_gains_the_column(tmp_path):
    path = tmp_path / "old.sqlite3"
    import sqlite3
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE tours (business_id TEXT NOT NULL, ref TEXT NOT NULL, "
                "join_code TEXT UNIQUE NOT NULL, title TEXT NOT NULL, venue_name TEXT NOT NULL, "
                "sign_language TEXT NOT NULL, fingerprint TEXT NOT NULL, "
                "published_at TEXT NOT NULL, PRIMARY KEY (business_id, ref))")
    old.execute("CREATE TABLE sessions (business_id TEXT, ref TEXT, tour_ref TEXT, "
                "position INTEGER, status TEXT, seq INTEGER, started_at TEXT, "
                "ended_at TEXT, PRIMARY KEY (business_id, ref))")
    old.commit()
    old.close()
    Database(path).initialize()
    check = sqlite3.connect(path)
    names = {row[1] for row in check.execute("PRAGMA table_info(tours)")}
    check.close()
    assert "visit_info" in names
