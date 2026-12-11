CREATE TABLE venues (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE tours (id TEXT PRIMARY KEY, venue_id TEXT NOT NULL, title TEXT NOT NULL,
  join_code TEXT UNIQUE NOT NULL, sign_language TEXT DEFAULT 'asl');
CREATE TABLE stops (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL, position INTEGER NOT NULL,
  title TEXT NOT NULL, text TEXT NOT NULL, simple_text TEXT, marker_id INTEGER,
  status TEXT DEFAULT 'draft');
CREATE TABLE media (id TEXT PRIMARY KEY, stop_id TEXT NOT NULL, format TEXT NOT NULL,
  url TEXT NOT NULL, cache_hash TEXT NOT NULL, bytes INTEGER, created_at TEXT);
CREATE TABLE sessions (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL, guide_token TEXT NOT NULL,
  current_position INTEGER DEFAULT 1, status TEXT DEFAULT 'live', started_at TEXT);
CREATE TABLE stat_events (id INTEGER PRIMARY KEY AUTOINCREMENT, venue_id TEXT, tour_id TEXT,
  type TEXT, format TEXT, stop_id TEXT, created_at TEXT);
