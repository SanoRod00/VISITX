# VisitX shared specification

VisitX: accessible tourism platform. Venues prepare content once; each visitor receives it
in their chosen format (sign video with captions, audio, picture guide, large captions, text).
A guide taps Next and every visitor phone follows, even offline.

## Folders and owners
- cloud/  Node 20 + TypeScript + Express + better-sqlite3. Owner: Sano (Codex).
- visit/src/engine/  trip pack, live stream, flash, replies, markers, sound. Owner: Sano (Codex).
- visit/src/screens/, visit/src/components/  Owner: teammate (Copilot).
- studio/  Workpeg Peg UI. Owner: teammate (Claude Code). Workpeg's studio/AGENTS.md rules win.
- studio/functions/  Workpeg Function (post-save hook to cloud webhook). Owner: Sano (Claude Code).

## Data model (SQLite)
```sql
CREATE TABLE venues (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE tours (id TEXT PRIMARY KEY, venue_id TEXT NOT NULL, title TEXT NOT NULL,
  join_code TEXT UNIQUE NOT NULL, sign_language TEXT DEFAULT 'asl');
CREATE TABLE stops (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL, position INTEGER NOT NULL,
  title TEXT NOT NULL, text TEXT NOT NULL, simple_text TEXT, marker_id INTEGER,
  status TEXT DEFAULT 'draft');   -- draft | approved | ready
CREATE TABLE media (id TEXT PRIMARY KEY, stop_id TEXT NOT NULL, format TEXT NOT NULL,
  url TEXT NOT NULL, cache_hash TEXT NOT NULL, bytes INTEGER, created_at TEXT);
CREATE TABLE sessions (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL, guide_token TEXT NOT NULL,
  current_position INTEGER DEFAULT 1, status TEXT DEFAULT 'live', started_at TEXT);
CREATE TABLE stat_events (id INTEGER PRIMARY KEY AUTOINCREMENT, venue_id TEXT, tour_id TEXT,
  type TEXT, format TEXT, stop_id TEXT, created_at TEXT);
```

## Stop JSON
```json
{ "id": "s2", "position": 2, "title": "The royal drum",
  "text": "This drum was played at the royal court to announce important events.",
  "simpleText": "This is a royal drum. It was played for big events.",
  "markerId": 2, "status": "ready",
  "media": { "sign": { "url": "/media/ab12.mp4", "bytes": 812000 },
             "audio": { "url": "/media/cd34.mp3", "bytes": 96000 },
             "picture": { "url": "/media/ef56.png", "steps": ["Look at the drum", "It is very old", "Kings used it"] } } }
```
Visitor formats: sign, audio, picture, captions, text.

## API
Visit app (public, no account):
- GET /api/tours/:joinCode  -> { tour, stops[] } (only ready stops)
- GET /api/tours/:joinCode/pack?format=  -> { files: [{url, bytes}], totalBytes }
- GET /api/sessions/:id/stream  (SSE) events: hello {position}, cue {position, at},
  caption {text, final}, alert {type, message}, end {}
- POST /api/sessions/:id/replies  { visitorId, cardId } or { visitorId, text }
- POST /api/describe  { stopId, image(base64) } -> { text }
- POST /api/stats/events  { type, format, tourId, stopId }

Studio:
- GET /api/studio/tours ; POST /api/studio/tours { title }
- POST /api/tours/:id/split  (audio file or { text }) -> draft stops
- GET /api/studio/tours/:id/stops ; PATCH /api/studio/stops/:id { title, text, simpleText }
- POST /api/studio/stops/:id/approve  (triggers generation)
- POST /api/studio/stops/:id/sign-upload  (multipart video)
- POST /api/sessions { tourId } -> { sessionId, joinCode, guideToken }
- POST /api/sessions/:id/cue { position }  (Authorization: Bearer guideToken)
- POST /api/sessions/:id/captions { text, final } ; POST /api/sessions/:id/alert { type, message }
- GET /api/sessions/:id/guide-stream?token=  (SSE) events: reply, joined {count, formats}, stop-ready
- GET /api/venues/:id/impact
Workpeg -> cloud:
- POST /api/webhooks/stop-approved  (HMAC-SHA256 header X-VisitX-Signature, WEBHOOK_SECRET)

## Visit engine hooks (visit/src/engine)
downloadPack(joinCode, format, onProgress); getStopMedia(stopId, format);
joinSession(sessionId, { onHello, onCue, onCaption, onAlert, onEnd, onStatus });
cueFlash({ calm }); sendReply(sessionId, { cardId } | { text });
startMarkerGuide({ onSpeak, onArrive }); describePhoto(stopId, imageBlob);
enableSoundAlerts(onAlarm); logEvent(type, data)

## Key rules
- Sign provider is swappable: SIGN_PROVIDER = mock | upload | signvrse | signapse.
- Every generated file is cached by sha256(format + language + voice/avatar + text). Never pay twice.
- Keys only in cloud/.env. Never in visit/ or studio/.
- Accessibility: labels on everything, 44pt targets, 4.5:1 contrast, 200% text, aria-live on stop
  changes, prefers-reduced-motion, calm mode, one soft flash per cue (never more than 3 per second).
