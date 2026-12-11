VisitX: Sano's build plan
Workpeg Kigali Tourism Hackathon, 11 to 12 December 2026. Owner: Sano Rodrigue (backend,
AI, real time, on-device ML). Teammate owns all screens (Studio Peg UI and Visit app UI) and
accessibility quality.




0. Your role in one paragraph
You build everything behind the screens. The cloud server that stores tours and stops and
sends live tour cues. The generator that turns an approved stop into sign video, audio and a
picture card. Every AI integration (Signvrse, speech to text, text to speech, the language model,
the vision model). The engine pieces inside the Visit app that your teammate's screens plug into
(offline trip pack, live stream client, flash cue, reply sending). And the machine learning features
that make the demo stand out: record and split, Describe, AprilTag guidance and YAMNet sound
alerts.




1. What you own and which agent builds it
 Part                      Folder                  Agent                    Priority

 A. Cloud server (API,     cloud/                  Codex                    Must
 database, media, live
 stream)

 B. Generator              cloud/src/genera        Codex, then Claude       Must
 (approved stop to         tor/ first, then        Code
 sign, audio, picture      studio/functions
 card)                     /

 C. AI integrations        cloud/src/ai/           Codex                    Must

 D. Live tour engine       cloud/src/live/         Codex                    Must
 (sessions, cues,
 captions, replies)

 E. Visit app engine       visit/src/engine        Codex                    Must
 hooks (trip pack,         /
 stream, flash, replies)
 Part                   Folder                  Agent                  Priority

 F. Record and split    cloud/src/ai/spl        Codex                  Should
 (talk to stops)        it.ts

 G. Describe button     cloud/src/ai/des        Codex                  Should
 backend                cribe.ts

 H. AprilTag guidance   visit/src/engine        Codex                  Bonus
                        /markers/

 I. YAMNet sound        visit/src/engine        Codex                  Bonus
 alerts                 /sound/

 J. Impact stats        cloud/src/stats/        Copilot                Should

 K. Workpeg Function    studio/functions        Claude Code            Must (Workpeg
 integration            /                                              integration is
                                                                       required)


Rule: one agent per folder, one Git branch per agent. You review and merge.




2. Repository layout
  None‎
  visitx/
    AGENTS.md                    root rules for all agents
    docs/SPEC.md                 the contract (sections 3 to 5 of this file)
    cloud/                       Node.js + Express + SQLite (you)
      src/
        server.ts
        db/                      schema.sql, seed.ts
        routes/                  tours.ts, sessions.ts, describe.ts, stats.ts,
  webhooks.ts
        live/                    hub.ts (SSE rooms)
        generator/               generateStop.ts, cache.ts
        ai/                      signvrse.ts, tts.ts, stt.ts, llm.ts, split.ts,
  describe.ts
        stats/
      media/                     generated files, served at /media
      .env                       never committed
    visit/                       React + Vite PWA (teammate builds screens, you build
  engine)
      src/engine/             tripPack.ts, liveStream.ts, flash.ts, replies.ts,
  markers/, sound/
    studio/                   Workpeg project created with `workpeg project create`
      (Workpeg's own AGENTS.md lives here. Never overwrite it.)
      functions/              your Generator Function




3. Data model (SQLite for the hackathon)
  SQL‎
  CREATE TABLE venues    (id TEXT PRIMARY KEY, name TEXT NOT NULL);

  CREATE TABLE tours     (id TEXT PRIMARY KEY, venue_id TEXT NOT NULL,
                          title TEXT NOT NULL, join_code TEXT UNIQUE NOT NULL,
                          sign_language TEXT DEFAULT 'asl');

  CREATE TABLE stops     (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL,
                          position INTEGER NOT NULL, title TEXT NOT NULL,
                          text TEXT NOT NULL, simple_text TEXT,
                          marker_id INTEGER,              -- AprilTag id, optional
                          status TEXT DEFAULT 'draft');   -- draft | approved | ready

  CREATE TABLE media     (id TEXT PRIMARY KEY, stop_id TEXT NOT NULL,
                          format TEXT NOT NULL,           -- sign | audio | picture
                          url TEXT NOT NULL, cache_hash TEXT NOT NULL,
                          bytes INTEGER, created_at TEXT);

  CREATE TABLE sessions (id TEXT PRIMARY KEY, tour_id TEXT NOT NULL,
                         guide_token TEXT NOT NULL, current_position INTEGER DEFAULT
  1,
                         status TEXT DEFAULT 'live', started_at TEXT);

  CREATE TABLE stat_events (id INTEGER PRIMARY KEY AUTOINCREMENT,
                         venue_id TEXT, tour_id TEXT, type TEXT,   -- join | format
  | stop_view | reply | describe
                         format TEXT, stop_id TEXT, created_at TEXT);



Status flow of a stop: draft (created or edited) to approved (staff tapped Approve) to ready
(all media generated).
4. API contract
Base URL comes from .env. All JSON. Visitors need no account.


Public (Visit app)
GET /api/tours/:joinCode


  JSON‎
  {
    "tour": { "id": "t1", "title": "Gorilla trek briefing", "venue": "Volcanoes
  demo", "signLanguage": "asl" },
    "stops": [
      {
        "id": "s2", "position": 2, "title": "Stay 7 metres away",
        "text": "Always stay at least seven metres from the gorillas.",
        "simpleText": "Stay far from the gorillas. Seven metres.",
        "markerId": 2,
        "media": {
          "sign":    { "url": "/media/ab12.mp4", "bytes": 812000 },
          "audio":   { "url": "/media/cd34.mp3", "bytes": 96000 },
          "picture": { "url": "/media/ef56.png", "steps": ["Stand back", "Seven
  metres", "Stay calm"] }
        }
      }
    ]
  }



Only stops with status ready are returned.

GET /api/tours/:joinCode/pack?format=sign|audio|picture|text Returns {
"files": [ { "url": "...", "bytes": 812000 } ], "totalBytes": 2400000
} for the trip pack download.

GET /api/sessions/:id/stream (Server-Sent Events, visitors) Events:

      -​   hello { "position": 2 } sent on connect and reconnect
      -​   cue { "position": 3, "at": "2026-12-11T10:00:00Z" }
      -​   caption { "text": "The hike takes about one hour.", "final": true
           }
      -​   alert { "type": "fire", "message": "Fire alarm. Please follow
           staff to the exit." }
      -​   end {}
POST /api/sessions/:id/replies body { "visitorId": "v7", "cardId":
"need-break" } or { "visitorId": "v7", "text": "How long is the hike?" }

POST /api/describe body { "stopId": "s2", "image":
"data:image/jpeg;base64,..." } returns { "text": "..." }

POST /api/stats/events body { "type": "format", "format": "sign",
"tourId": "t1", "stopId": null }


Guide (Studio Peg)
POST /api/sessions body { "tourId": "t1" } returns { "sessionId": "...",
"joinCode": "GOR1", "guideToken": "..." }

POST /api/sessions/:id/cue header Authorization: Bearer <guideToken>, body
{ "position": 3 }

POST /api/sessions/:id/captions (guard with guideToken) body { "text": "...",
"final": true }

POST /api/sessions/:id/alert (guideToken) body { "type": "fire", "message":
"..." }

GET /api/sessions/:id/guide-stream?token=<guideToken> (SSE for Studio)
Events: reply { "visitorId": "v7", "cardId": "need-break", "text": null },
joined { "count": 4, "formats": { "sign": 1, "audio": 1, "picture": 1,
"captions": 1 } }

Token goes in the URL because browsers cannot add headers to an EventSource. Workpeg
pages can open SSE streams, so this works from the Peg.

GET /api/venues/:id/impact returns { "stopsReady": 4, "formatsPerStop":
4, "visitorsByFormat": { "sign": 12, "audio": 7, "picture": 5,
"captions": 9 }, "replies": 18 }


Workpeg to cloud
POST /api/webhooks/stop-approved signed with an HMAC header
X-VisitX-Signature using WEBHOOK_SECRET. Body: the stop (id, tourId, position, title, text,
simpleText, markerId). The cloud then generates media (Plan A) or receives media URLs from
the Workpeg Function (Plan B).
5. Part by part

A. Cloud server (Codex, must)
   -​   Express with JSON body limit raised to 10 MB (Describe photos).
   -​   SQLite via better-sqlite3. schema.sql plus seed.ts that creates one venue, one
        demo tour (joinCode: GOR1) and four stops.
   -​   Serve cloud/media at /media with long cache headers (files never change, names
        are hashes).
   -​   CORS open to the Visit app origin and the Workpeg Peg origin.
   -​   GET /api/health for quick checks.
   -​   Mock mode: if MOCK_MEDIA=true, return placeholder media so the teammate can build
        screens on hour one.


B. Generator (Codex first, then Claude Code)
Function generateStop(stop):

   1.​ For each format, compute cache_hash = sha256(format + language +
       avatar + voice + text).
   2.​ If a file with that hash exists, reuse it. Never pay twice.
   3.​ Sign: call Signvrse with stop.text, sign language asl, one fixed avatar. Save MP4 to
       media/<hash>.mp4.
   4.​ Audio: text to speech on stop.text (a slightly richer description is fine). Save
       media/<hash>.mp3.
   5.​ Picture card: ask the language model for 3 very short steps from stop.simpleText,
       render a simple card image (or reuse a venue photo) and store steps as JSON.
   6.​ Insert media rows, set stop status to ready.
   7.​ Push a stop-ready event to the Studio guide stream so the preview refreshes.

Plan A (do first): generation runs in the cloud, triggered by the webhook. Plan B (Workpeg
integration showcase): a Workpeg Function registered as a post-save hook on the stops table
runs when status becomes approved and calls the cloud webhook. If the Function can make
outbound calls and run long enough, move the generation itself into the Function later. Confirm
limits with the organisers first.


C. AI integrations (Codex, must)
 File                            Service                         Notes

 ai/signvrse.ts                  Signvrse API (POST              Server-side key only. Retry
                                 /v1/videos, asl or ksl)         once on failure. Log signs
 File                            Service                          Notes

                                                                  used. Show names as
                                                                  on-screen text because
                                                                  unknown words are
                                                                  fingerspelled

 ai/tts.ts                       Piper (local, open source)       Must produce real files for the
                                 with ffmpeg to MP3, or a         trip pack
                                 cloud voice API

 ai/stt.ts                       Hosted Whisper API               Pass a venue word list as the
                                                                  prompt (Kinigi, Volcanoes,
                                                                  Nyungwe)

 ai/llm.ts                       Any vision-capable model         JSON output mode
                                 you have credits for

 ai/split.ts                     uses llm.ts                      See F

 ai/describe.ts                  uses llm.ts with image           See G
                                 input


Keys in .env: SIGNVRSE_API_KEY, LLM_API_KEY, STT_API_KEY, WEBHOOK_SECRET,
PUBLIC_BASE_URL, SIGN_AVATAR, MOCK_MEDIA.


D. Live tour engine (Codex, must)
   -​   live/hub.ts keeps, per session, a set of visitor SSE connections and a set of guide
        SSE connections.
   -​   On visitor connect: send hello with current_position. Send a comment ping every
        20 seconds so proxies do not close the stream.
   -​   cue: check guideToken, update current_position, broadcast cue to all visitors in
        that session.
   -​   captions and alert: broadcast to visitors.
   -​   replies: forward to the guide stream, log a stat event.
   -​   Joined count: update and push joined to the guide stream when visitors connect or
        leave.
   -​   Later, for scale: Redis pub/sub between server instances. Not for the hackathon.

Local mode (no internet at the venue): the laptop runs cloud/ and creates a Wi-Fi hotspot.
Phones open https://<laptop-ip>:port. HTTPS matters: phones only allow offline mode
and the camera on secure origins. Options: create a local certificate with mkcert and install its
root on the demo phones, or on the demo Android phones enable the Chrome flag that treats
the laptop's address as secure. Test this before the event day. Fallback: keep Wi-Fi on for sync
and prove offline content by putting one phone in airplane mode and playing stops from the trip
pack.


E. Visit app engine hooks (Codex, must)
Your teammate's screens call these. Keep them small and well named.

   -​     tripPack.ts
             -​ downloadPack(joinCode, format, onProgress) fetches the pack list
                and stores every file with the Cache API in a cache named
                pack-<tourId>-<format>.
             -​ getStopMedia(stopId, format) returns a local object URL from the cache,
                falling back to the network.
             -​ Service worker through vite-plugin-pwa: app shell precached, /media/*
                cache first.
   -​     liveStream.ts
             -​ joinSession(sessionId, handlers) opens an EventSource, handles
                hello, cue, caption, alert, end, reconnects automatically and jumps to the
                current stop on hello.
   -​     flash.ts
             -​ cueFlash({ calm }): one soft full-screen flash of about 300 ms, never
                repeated quickly (safety rule: never more than three flashes per second). In calm
                mode use a coloured border instead. Call navigator.vibrate(200) when
                the phone supports it (Android).
             -​ Respect prefers-reduced-motion.
   -​     replies.ts
             -​ sendReply(sessionId, { cardId | text }) with a visitor id saved in
                local storage.


F. Record and split (Codex, should)
   1.​ Studio records audio (Workpeg recording widget) or the guide pastes text.
   2.​ POST /api/tours/:id/split with the audio file or text.
   3.​ Speech to text, then the language model with this instruction:


  None‎
  You split a tour guide's talk into stops for accessible tourism.
  Return JSON: {"stops":[{"title":"","text":"","simpleText":""}]}.
  Rules: 3 to 6 stops, one topic each. "text" keeps the guide's meaning in clear,
  short sentences. "simpleText" uses very simple words, at most 2 short sentences.
  Never add facts that are not in the talk. Keep every safety instruction exactly.
   4.​ Insert stops as draft. Staff edit and approve in Studio.


G. Describe backend (Codex, should)
Instruction to the vision model:


  None‎
  You help a blind visitor at a tourism venue. Describe what is in the photo in
  at most 3 short sentences. Use the venue information below for names, history
  and meaning. If the photo does not match the information, describe only what
  you can see and say you are not sure what it is. Never invent facts.
  Venue information: <stop.text>



Cache answers per stop and image hash. Limit to 10 requests per visitor per tour.


H. AprilTag guidance (Codex, bonus)
   -​     Print tag family tag36h11, IDs 1 to 4, at a known width (for example 15 cm), one per
          poster.
   -​     Run a browser detector (an AprilTag WebAssembly port or js-aruco2, whichever is
          faster on the demo phone) on camera frames about 5 times per second.
   -​     Distance: distance = realTagWidth * focalLengthPx / tagWidthPx.
          Calibrate focalLengthPx once by holding a tag at 1 metre.
   -​     Direction: compare the tag centre to the image centre: left, ahead or right.
   -​     Speak with speechSynthesis at most every 2 seconds: "Exhibit 2, three metres
          ahead, slightly left." When closer than about 1 metre, open that stop.


I. YAMNet sound alerts (Codex, bonus)
   -​     Load YAMNet for TensorFlow.js only when the visitor turns on Sound alerts.
   -​     Feed 16 kHz mono audio in roughly one-second frames.
   -​     Watch the smoke alarm and fire alarm classes. Trigger when the score stays above the
          threshold (start at 0.3) for 3 frames in a row.
   -​     Show a red full-screen alert with text, one vibration, no strobing. Audio never leaves the
          phone.


J. Impact stats (Copilot, should)
   -​     Log join, format, stop_view, reply, describe events (no personal data).
   -​     GET /api/venues/:id/impact aggregates them for the Studio counters.
K. Workpeg Function (Claude Code, must)
  -​     Inside studio/ (created by workpeg project create), add a Function registered
         as a post-save hook on the stops table.
  -​     When a row changes to approved, call POST
         {PUBLIC_BASE_URL}/api/webhooks/stop-approved with an HMAC signature.
  -​     Read Workpeg's generated AGENTS.md first. Pin the SDK version. Test locally with
         Docker.
  -​     Studio Peg calls the cloud with the Peg's http capability and listens with its events
         (SSE) capability.




6. Timeline

Before the event (only if pre-event code is not allowed, do setup and docs
only)
  -​     Accounts and keys: Signvrse (waiting on Kenneth), a language model API, a Whisper
         API.
  -​     Install: Node 20+, Python, pip install workpeg (pinned), Docker Desktop, Piper,
         ffmpeg, mkcert, ngrok or Cloudflare Tunnel.
  -​     Test: one Signvrse render with curl, one Piper audio file, one LLM JSON call.
  -​     Print AprilTags. Write the 4-stop demo script.
  -​     Put this file and SPEC.md in the repo.


Day 1
Hours                             Goal                            Done when

0 to 3                            Cloud skeleton, SQLite, seed, Teammate gets demo tour
                                  mock media, tunnel            JSON from her phone

3 to 6                            Generator with cache: TTS,      All 4 demo stops are ready
                                  Signvrse, picture card          with real media

6 to 9                            Sessions, SSE hub, cue,         Guide cue changes all
                                  captions, replies               phones within 1 second

9 to 12                           Workpeg Function hook to        Approving in Studio produces
                                  webhook, Studio wired to        media automatically
                                  cloud
Day 2
Hours                          Goal                            Done when

0 to 3                         Trip pack offline, flash,       Airplane-mode phone plays
                               reconnect. Record and split     every stop. 20 second talk
                                                               becomes stops

3 to 6                         Describe, then AprilTags        Photo of the demo object
                                                               gives a correct spoken
                                                               answer. Phone guides to
                                                               poster 2

6 to 8                         YAMNet (only if stable),        Alarm sound flashes the
                               impact stats                    phone. Studio shows
                                                               counters

8 onward                       Freeze. Pre-generate            Demo runs start to finish
                               everything. Record backup       without touching code
                               videos of Acts 2, 4, 6.
                               Rehearse 3 times




7. Demo acceptance checklist
     ​ Act 1: 20 second recording becomes approved stops with sign, audio and picture card.
     ​ Act 2: AprilTag guidance speaks distance and direction (or backup video).
     ​ Act 3: Next updates four phones, each in its own format, with one soft flash.
     ​ Act 3: one phone in airplane mode still plays its stops.
     ​ Act 4: Describe answers in the venue's own words (or backup video).
     ​ Act 5: picture card reply appears and is read aloud on the guide screen. Guide answer
       appears as captions.
     ​ Act 6: alarm sound triggers the red alert (or cut and mention as next).
     ​ Act 7: impact counters show real numbers from the demo.
8. Risks and fallbacks
 Risk                                              Fallback

 Signvrse access late or credits run out           Pre-render the demo stops as soon as
                                                   access arrives. Captions and text still work

 Workpeg Function cannot call outside or           Plan A: cloud generates. Function only sends
 times out                                         the webhook, or Studio calls the cloud directly

 HTTPS problems on local hotspot                   Keep Wi-Fi with a tunnel, prove offline with
                                                   airplane mode

 AprilTag or YAMNet unreliable on stage            Backup videos, keep them as "next steps"

 Speech to text mishears names                     Venue word list, and staff edit before approval

 Agents produce conflicting code                   One agent per folder, SPEC.md is the
                                                   contract, review before merging




9. First prompts for your agents
Codex (in cloud/):

        Read docs/SPEC.md. Build the cloud server in cloud/ with Node 20, Express,
        TypeScript and better-sqlite3. Implement the schema, a seed with demo tour GOR1
        and 4 stops, MOCK_MEDIA mode, GET /api/health, GET /api/tours/:joinCode and
        the /media static route. Keys only from .env. Stop when these run and show me
        how to test them with curl.

Codex (live engine):

        Add the live tour engine from section D of SPEC.md: sessions, SSE streams for
        visitors and guides, cue, captions, replies, alert, joined counts, 20 second pings,
        and reconnect behaviour where hello sends the current position. Add a small script
        that simulates 4 visitors so I can test.

Claude Code (in studio/functions/):
Read studio/AGENTS.md first and follow it. Create a Workpeg Function that runs as
a post-save hook on the stops table. When status becomes approved, send the
stop to PUBLIC_BASE_URL/api/webhooks/stop-approved with an HMAC-SHA256
signature using WEBHOOK_SECRET. Do not change any UI files. Tell me how to
test it locally with Docker.
