"""SQLite schema and small data-access layer for the VisitX cloud."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS businesses (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  subject TEXT NOT NULL,
  name TEXT,
  role TEXT NOT NULL,
  UNIQUE (business_id, subject),
  FOREIGN KEY (business_id) REFERENCES businesses(id)
);
CREATE TABLE IF NOT EXISTS signins (
  binding_digest TEXT PRIMARY KEY,
  state TEXT NOT NULL,
  code_verifier TEXT NOT NULL,
  nonce TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  used_at TEXT
);
CREATE TABLE IF NOT EXISTS tours (
  business_id TEXT NOT NULL,
  ref TEXT NOT NULL,
  join_code TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL,
  venue_name TEXT NOT NULL,
  sign_language TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  published_at TEXT NOT NULL,
  PRIMARY KEY (business_id, ref)
);
CREATE TABLE IF NOT EXISTS stops (
  business_id TEXT NOT NULL,
  tour_ref TEXT NOT NULL,
  ref TEXT NOT NULL,
  position INTEGER NOT NULL,
  body TEXT NOT NULL,
  PRIMARY KEY (business_id, ref)
);
CREATE TABLE IF NOT EXISTS sessions (
  business_id TEXT NOT NULL,
  ref TEXT NOT NULL,
  tour_ref TEXT NOT NULL,
  position INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'live',
  seq INTEGER NOT NULL DEFAULT 0,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  PRIMARY KEY (business_id, ref)
);
CREATE TABLE IF NOT EXISTS replies (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  session_ref TEXT NOT NULL,
  visitor_id TEXT NOT NULL,
  card_id TEXT,
  text TEXT,
  idempotency_key TEXT NOT NULL,
  created_at TEXT NOT NULL,
  leased_until TEXT,
  UNIQUE (session_ref, visitor_id, idempotency_key)
);
CREATE TABLE IF NOT EXISTS stat_events (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  tour_ref TEXT,
  stop_ref TEXT,
  type TEXT NOT NULL,
  format TEXT,
  created_at TEXT NOT NULL,
  leased_until TEXT
);
CREATE INDEX IF NOT EXISTS stops_by_tour ON stops (business_id, tour_ref, position);
CREATE INDEX IF NOT EXISTS sessions_by_tour ON sessions (business_id, tour_ref, status);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def upsert_development_member(
        self, business_id: str, business_name: str, subject: str, name: str, role: str
    ) -> dict[str, str]:
        member_id = f"{business_id}:{subject}"
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO businesses (id, name) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name = excluded.name",
                (business_id, business_name),
            )
            connection.execute(
                "INSERT INTO members (id, business_id, subject, name, role) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(business_id, subject) DO UPDATE SET name = excluded.name, role = excluded.role",
                (member_id, business_id, subject, name, role),
            )
        return {"id": member_id, "business_id": business_id, "name": name, "role": role}

    def member(self, business_id: str, member_id: str) -> sqlite3.Row | None:
        with self.connection() as connection:
            return connection.execute(
                "SELECT id, business_id, name, role FROM members WHERE business_id = ? AND id = ?",
                (business_id, member_id),
            ).fetchone()

    def public_tour(self, join_code: str) -> dict[str, object] | None:
        with self.connection() as connection:
            tour = connection.execute(
                "SELECT business_id, ref, join_code, title, venue_name, sign_language "
                "FROM tours WHERE join_code = ?",
                (join_code.upper(),),
            ).fetchone()
            if tour is None:
                return None
            stops = connection.execute(
                "SELECT body FROM stops WHERE business_id = ? AND tour_ref = ? ORDER BY position",
                (tour["business_id"], tour["ref"]),
            ).fetchall()
            session = connection.execute(
                "SELECT position, status, seq FROM sessions WHERE business_id = ? AND tour_ref = ? "
                "AND status = 'live' ORDER BY started_at DESC LIMIT 1",
                (tour["business_id"], tour["ref"]),
            ).fetchone()
        return {
            "tour": {
                "ref": tour["ref"],
                "title": tour["title"],
                "venue": tour["venue_name"],
                "joinCode": tour["join_code"],
                "signLanguage": tour["sign_language"],
            },
            "stops": [json.loads(stop["body"]) for stop in stops],
            "live": (
                {"position": session["position"], "status": session["status"], "seq": session["seq"]}
                if session is not None
                else None
            ),
        }
