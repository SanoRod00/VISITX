"""A tour's optional type travels from Publish to Explore (GET /api/v1/tours)."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from app.database import Database
from app.main import create_app
from tests.test_initial_api import settings
from tests.test_live_path import tour_body
from tests.test_replies import signed_in


def publish(client: TestClient, studio: dict, body: dict):
    return client.put("/api/v1/studio/tours/museum-highlights", json=body, headers=studio)


def test_type_reaches_explore_and_the_tour(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        assert client.get("/api/v1/tours").json() == {"tours": []}
        studio = signed_in(client)
        body = tour_body()
        body["type"] = "museum"
        assert publish(client, studio, body).status_code == 200
        listed = client.get("/api/v1/tours").json()["tours"]
        assert listed == [{"code": "DEMO1", "title": body["title"],
                           "venue": body["venue"]["name"], "type": "museum"}]
        assert client.get("/api/v1/tours/DEMO1").json()["tour"]["type"] == "museum"

        body = tour_body("f2")
        body["type"] = ""                               # a blank column: Other
        assert publish(client, studio, body).status_code == 200
        assert client.get("/api/v1/tours").json()["tours"][0]["type"] == "other"

        body = tour_body("f3")                          # no type at all: Other
        assert publish(client, studio, body).status_code == 200
        assert client.get("/api/v1/tours/DEMO1").json()["tour"]["type"] == "other"


def test_unknown_type_is_refused(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        studio = signed_in(client)
        body = tour_body()
        body["type"] = "zoo"
        assert publish(client, studio, body).status_code == 422


def test_older_database_gains_the_type_column(tmp_path):
    path = tmp_path / "old.sqlite3"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE tours (business_id TEXT NOT NULL, ref TEXT NOT NULL, "
                "join_code TEXT UNIQUE NOT NULL, title TEXT NOT NULL, venue_name TEXT NOT NULL, "
                "sign_language TEXT NOT NULL, fingerprint TEXT NOT NULL, visit_info TEXT, "
                "published_at TEXT NOT NULL, PRIMARY KEY (business_id, ref))")
    old.execute("CREATE TABLE sessions (business_id TEXT, ref TEXT, tour_ref TEXT, "
                "position INTEGER, status TEXT, seq INTEGER, started_at TEXT, "
                "ended_at TEXT, updated_at TEXT, PRIMARY KEY (business_id, ref))")
    old.commit()
    old.close()
    Database(path).initialize()
    check = sqlite3.connect(path)
    names = {row[1] for row in check.execute("PRAGMA table_info(tours)")}
    check.close()
    assert "tour_type" in names
