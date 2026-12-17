"""SQLite schema and small data-access layer for the VisitX cloud."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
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
  visit_info TEXT,
  tour_type TEXT,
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
  updated_at TEXT,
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
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(sessions)")}
            if "updated_at" not in columns:  # databases made before the column
                connection.execute("ALTER TABLE sessions ADD COLUMN updated_at TEXT")
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(tours)")}
            if "visit_info" not in columns:  # databases made before the column
                connection.execute("ALTER TABLE tours ADD COLUMN visit_info TEXT")
            if "tour_type" not in columns:  # databases made before the column
                connection.execute("ALTER TABLE tours ADD COLUMN tour_type TEXT")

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
                "SELECT business_id, ref, join_code, title, venue_name, sign_language, "
                "visit_info, tour_type FROM tours WHERE join_code = ?",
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
                "type": tour["tour_type"] or "other",
            },
            "stops": [json.loads(stop["body"]) for stop in stops],
            "visitInfo": json.loads(tour["visit_info"]) if tour["visit_info"] else None,
            "live": (
                {"position": session["position"], "status": session["status"], "seq": session["seq"]}
                if session is not None
                else None
            ),
        }

    def published_tours(self) -> list[dict[str, str]]:
        """Every published tour, for Explore: no stops, no business."""
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT join_code, title, venue_name, tour_type FROM tours "
                "ORDER BY title COLLATE NOCASE, join_code"
            ).fetchall()
        return [
            {"code": row["join_code"], "title": row["title"], "venue": row["venue_name"],
             "type": row["tour_type"] or "other"}
            for row in rows
        ]

    # ---- studio: tours ---------------------------------------------------

    def publish_tour(self, business_id: str, ref: str, tour: dict) -> dict:
        """Replace the public copy of one tour. Raises Problem 409 when
        another tour holds the join code."""
        from .problems import Problem

        code = tour["joinCode"]
        stops = tour["stops"]
        with self.connection() as connection:
            holder = connection.execute(
                "SELECT business_id, ref FROM tours WHERE join_code = ?", (code,)
            ).fetchone()
            if holder is not None and (holder["business_id"], holder["ref"]) != (business_id, ref):
                raise Problem(409, "join-code-taken", "Another tour uses this join code.")
            current = connection.execute(
                "SELECT fingerprint, join_code FROM tours WHERE business_id = ? AND ref = ?",
                (business_id, ref),
            ).fetchone()
            if current is not None and current["fingerprint"] == tour["fingerprint"]:
                count = connection.execute(
                    "SELECT COUNT(*) FROM stops WHERE business_id = ? AND tour_ref = ?",
                    (business_id, ref),
                ).fetchone()[0]
                return {"ref": ref, "joinCode": current["join_code"], "stops": count,
                        "fingerprint": tour["fingerprint"], "unchanged": True}
            connection.execute(
                "INSERT INTO tours (business_id, ref, join_code, title, venue_name, sign_language, "
                "fingerprint, visit_info, tour_type, published_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(business_id, ref) DO UPDATE SET join_code = excluded.join_code, "
                "title = excluded.title, venue_name = excluded.venue_name, "
                "sign_language = excluded.sign_language, fingerprint = excluded.fingerprint, "
                "visit_info = excluded.visit_info, tour_type = excluded.tour_type, "
                "published_at = excluded.published_at",
                (business_id, ref, code, tour["title"], tour["venue"]["name"],
                 tour["signLanguage"], tour["fingerprint"],
                 json.dumps(tour["visitInfo"], separators=(",", ":"))
                 if tour.get("visitInfo") else None,
                 tour.get("type"),
                 now_iso()),
            )
            connection.execute(
                "DELETE FROM stops WHERE business_id = ? AND tour_ref = ?", (business_id, ref)
            )
            for stop in stops:
                # A stop ref moved from another tour of this business moves here.
                connection.execute(
                    "DELETE FROM stops WHERE business_id = ? AND ref = ?",
                    (business_id, stop["ref"]),
                )
                connection.execute(
                    "INSERT INTO stops (business_id, tour_ref, ref, position, body) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (business_id, ref, stop["ref"], stop["position"],
                     json.dumps(stop, separators=(",", ":"))),
                )
        return {"ref": ref, "joinCode": code, "stops": len(stops),
                "fingerprint": tour["fingerprint"], "unchanged": False}

    def delete_tour(self, business_id: str, ref: str) -> None:
        with self.connection() as connection:
            connection.execute(
                "DELETE FROM stops WHERE business_id = ? AND tour_ref = ?", (business_id, ref)
            )
            connection.execute(
                "UPDATE sessions SET status = 'ended', ended_at = ? "
                "WHERE business_id = ? AND tour_ref = ? AND status = 'live'",
                (now_iso(), business_id, ref),
            )
            connection.execute(
                "DELETE FROM tours WHERE business_id = ? AND ref = ?", (business_id, ref)
            )

    # ---- studio: sessions --------------------------------------------------

    def tour_stops(self, business_id: str, ref: str) -> list[dict] | None:
        """The published stops of one tour, in order, or None when the tour
        is not published."""
        with self.connection() as connection:
            if connection.execute(
                "SELECT 1 FROM tours WHERE business_id = ? AND ref = ?", (business_id, ref)
            ).fetchone() is None:
                return None
            rows = connection.execute(
                "SELECT body FROM stops WHERE business_id = ? AND tour_ref = ? ORDER BY position",
                (business_id, ref),
            ).fetchall()
        return [json.loads(row["body"]) for row in rows]

    def tour_row(self, business_id: str, ref: str) -> sqlite3.Row | None:
        with self.connection() as connection:
            return connection.execute(
                "SELECT t.join_code, (SELECT COUNT(*) FROM stops s WHERE s.business_id = "
                "t.business_id AND s.tour_ref = t.ref) AS stop_count "
                "FROM tours t WHERE t.business_id = ? AND t.ref = ?",
                (business_id, ref),
            ).fetchone()

    def session_row(self, business_id: str, ref: str) -> sqlite3.Row | None:
        with self.connection() as connection:
            return connection.execute(
                "SELECT ref, tour_ref, position, status, seq, started_at, ended_at, updated_at "
                "FROM sessions WHERE business_id = ? AND ref = ?",
                (business_id, ref),
            ).fetchone()

    def live_session_refs(self, business_id: str, tour_ref: str) -> list[str]:
        with self.connection() as connection:
            return [
                row["ref"]
                for row in connection.execute(
                    "SELECT ref FROM sessions WHERE business_id = ? AND tour_ref = ? "
                    "AND status = 'live'",
                    (business_id, tour_ref),
                ).fetchall()
            ]

    def start_session(self, business_id: str, ref: str, tour_ref: str) -> list[str]:
        """Create the session, ending any other live one of that tour.
        Returns the refs of the sessions it ended. Starting the same ref
        again changes nothing (the Studio's Send again may repeat it)."""
        with self.connection() as connection:
            existing = connection.execute(
                "SELECT tour_ref FROM sessions WHERE business_id = ? AND ref = ?",
                (business_id, ref),
            ).fetchone()
            if existing is not None:
                return []
            ended = [
                row["ref"]
                for row in connection.execute(
                    "SELECT ref FROM sessions WHERE business_id = ? AND tour_ref = ? "
                    "AND status = 'live'",
                    (business_id, tour_ref),
                ).fetchall()
            ]
            connection.execute(
                "UPDATE sessions SET status = 'ended', ended_at = ?, updated_at = ?, "
                "seq = seq + 1 WHERE business_id = ? AND tour_ref = ? AND status = 'live'",
                (now_iso(), now_iso(), business_id, tour_ref),
            )
            # seq only grows within a tour, across sessions, so a phone that
            # missed an end still sees the next session's hello as newer.
            last = connection.execute(
                "SELECT COALESCE(MAX(seq), -1) FROM sessions WHERE business_id = ? "
                "AND tour_ref = ?",
                (business_id, tour_ref),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO sessions (business_id, ref, tour_ref, position, status, seq, "
                "started_at, updated_at) VALUES (?, ?, ?, 1, 'live', ?, ?, ?)",
                (business_id, ref, tour_ref, last + 1, now_iso(), now_iso()),
            )
        return ended

    def cue_session(self, business_id: str, ref: str, position: int) -> dict:
        at = now_iso()
        with self.connection() as connection:
            connection.execute(
                "UPDATE sessions SET position = ?, seq = seq + 1, updated_at = ? "
                "WHERE business_id = ? AND ref = ? AND status = 'live'",
                (position, at, business_id, ref),
            )
            seq = connection.execute(
                "SELECT seq FROM sessions WHERE business_id = ? AND ref = ?", (business_id, ref)
            ).fetchone()["seq"]
        return {"position": position, "seq": seq, "at": at}

    def end_session(self, business_id: str, ref: str) -> dict | None:
        """End a live session. None when it had already ended."""
        at = now_iso()
        with self.connection() as connection:
            changed = connection.execute(
                "UPDATE sessions SET status = 'ended', ended_at = ?, updated_at = ?, "
                "seq = seq + 1 WHERE business_id = ? AND ref = ? AND status = 'live'",
                (at, at, business_id, ref),
            ).rowcount
            if changed == 0:
                return None
            seq = connection.execute(
                "SELECT seq FROM sessions WHERE business_id = ? AND ref = ?", (business_id, ref)
            ).fetchone()["seq"]
        return {"seq": seq, "at": at}

    # ---- public: live ----------------------------------------------------

    def live_by_code(self, join_code: str) -> dict | None:
        """The live session of the tour with this join code, or None."""
        with self.connection() as connection:
            row = connection.execute(
                "SELECT s.business_id, s.tour_ref, s.ref, s.position, s.status, s.seq, "
                "s.started_at, COALESCE(s.updated_at, s.started_at) AS updated_at "
                "FROM tours t JOIN sessions s ON s.business_id = t.business_id "
                "AND s.tour_ref = t.ref WHERE t.join_code = ? AND s.status = 'live' "
                "ORDER BY s.started_at DESC LIMIT 1",
                (join_code.upper(),),
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    # ---- replies: wait here until the Studio collects them ------------------

    def add_reply(self, business_id: str, session_ref: str, visitor_id: str,
                  card_id: str | None, text: str | None, key: str) -> str:
        """Store one reply; the same visitor and Idempotency-Key in the same
        session gives back the first one's id."""
        reply_id = uuid.uuid4().hex
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO replies (id, business_id, session_ref, visitor_id, card_id, text, "
                "idempotency_key, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(session_ref, visitor_id, idempotency_key) DO NOTHING",
                (reply_id, business_id, session_ref, visitor_id, card_id, text, key, now_iso()),
            )
            return connection.execute(
                "SELECT id FROM replies WHERE session_ref = ? AND visitor_id = ? "
                "AND idempotency_key = ?",
                (session_ref, visitor_id, key),
            ).fetchone()["id"]

    def lease_replies(self, business_id: str, limit: int, seconds: int = 120) -> list[dict]:
        """Up to `limit` replies nobody holds, oldest first, each leased to
        this caller for `seconds`. Replies older than 30 days are purged."""
        now = datetime.now(timezone.utc)
        stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        until = (now + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
        month_ago = (now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.connection() as connection:
            connection.execute("DELETE FROM replies WHERE created_at < ?", (month_ago,))
            rows = connection.execute(
                "SELECT id, session_ref, visitor_id, card_id, text, created_at FROM replies "
                "WHERE business_id = ? AND (leased_until IS NULL OR leased_until <= ?) "
                "ORDER BY created_at, rowid LIMIT ?",
                (business_id, stamp, limit),
            ).fetchall()
            connection.executemany(
                "UPDATE replies SET leased_until = ? WHERE id = ?",
                [(until, row["id"]) for row in rows],
            )
        return [
            {"id": row["id"], "sessionRef": row["session_ref"], "visitorId": row["visitor_id"],
             "cardId": row["card_id"], "text": row["text"], "createdAt": row["created_at"]}
            for row in rows
        ]

    def ack_replies(self, business_id: str, ids: list[str]) -> int:
        with self.connection() as connection:
            return sum(
                connection.execute(
                    "DELETE FROM replies WHERE business_id = ? AND id = ?", (business_id, rid)
                ).rowcount
                for rid in ids
            )


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
