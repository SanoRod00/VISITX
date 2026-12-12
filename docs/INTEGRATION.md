# Merging the visit screens with main

For Teta. What already exists on `main`, how to plug your screens into it, and how to merge
without fighting over the same files.

## What exists on main

**Routes, all served by the cloud from `visit/dist`:**

| Route | What it is |
| --- | --- |
| `/audio.html?code=DEMO1` | The audio guide for blind visitors (`visit/src/audio`). |
| `/visit.html?code=DEMO1[&format=sign\|captions\|text]` | A plain fallback visitor page (`visit/src/visitor`). The share links and QR use it until your screens land. |
| `/join/<code>[?format=...]` | Yours. Today it falls back to `index.html`. |
| `/api/v1/...`, `/media/...` | The cloud. Same origin as the pages. |

**The engine (`visit/src/engine`).** Import from `visit/src/engine/index.ts`:

- `followTour(code, onChange)` returns `{ leave() }`. This is the one call a screen needs. It
  loads the tour, follows the guide live, reconnects by itself, and calls `onChange(snapshot)` on
  every change. The snapshot holds:
  - `tour`
  - `position` (1-based, `null` before the guide starts)
  - `stop` (the current stop)
  - `status` (`"live" | "polling" | "waiting" | "offline"`)
  - `ended`
  - `error`
  - `caption`
  - `alert`
- `sendReply(code, { cardId })` sends a reply card. It retries safely.
- `fetchTour(code)`, `joinSession(code, handlers)` and `cleanJoinCode(code)` are lower-level.
- Every request sends `ngrok-skip-browser-warning: 1`, so phones work through ngrok.

**The audio guide.** `import { AudioGuide } from "../audio/index.ts"`, then render
`<AudioGuide joinCode="DEMO1" />`. It handles speech, sounds, wake lock, the lock-screen controls,
the "My screen reader" mode, and its own reply cards. See `visit/src/audio/README.md`.

**Published stop fields**, from `GET /api/v1/tours/<code>`:

- Always: `ref`, `position`, `title`, `text`, `simpleText`, `markerId`, `pictureSteps`,
  `audioDescription`, `media`.
- Optional: `signText`, `sensoryNote`, `touchNote`, `audioMore`.
- `media` is `{ sign?, audio?, picture? }`, each `{ url, bytes }`.
- Media URLs are paths (`/media/<key>.mp4`). Use them as they are.

**Reply card ids** (`docs/demo/reply-cards.json`):

- `yes`, `no`, `repeat`, `write`, `need-break`, `toilet`, `question`, `help`, `help-moving`
- For the audio guide: `describe-again`, `can-touch`

**Rule:** visitors never see or hear a writer's note. Drop any sentence that starts with
`CHECK:` or contains `[`. The cloud already does this when a tour is published. For text you
show yourself, use `forVisitors(text)` from `visit/src/audio/index.ts`.

## Reuse, don't rebuild

- **Live tour state:** use `followTour` instead of `src/mocks/engine.ts`. Your mock's shape is
  different, so a one-line `export *` swap will not type-check. Adapt it like this:

  | Your mock | main |
  | --- | --- |
  | `stop.id` | `stop.ref` |
  | `joinSession(sessionId, h)` returns a function | `followTour(code, onChange)` returns `{ leave() }`. There is no session id; the join code is enough. |
  | `media.picture.steps` | `stop.pictureSteps` |
  | status `reconnecting` | `polling` / `waiting` |
  | `sendReply(...)` | `sendReply(code, { cardId })` |
  | `data.visitInfo` (KnowBeforeScreen) | `tour.visitInfo` from `GET /tours/:code`, or `null` (docs/SPEC.md, Know before you go). The adapter passes it through. |
  | (the visitor's format) | `joinSession(sessionId, handlers, { format })` on the adapter, so the guide's Live page counts phones by format. `state/tour.tsx` passes it. |

- **Audio format:** render `<AudioGuide joinCode={code} />` in your Audio view, or send the visitor
  to `/audio.html?code=<code>`.
- **Writer's notes:** use `forVisitors(text)` before you show any stop text.
- **Type check:** the engine, audio and visitor code already compile under your stricter tsconfig
  (`noUnusedLocals`, `erasableSyntaxOnly`).

## Switch-over, when your `/join/<code>` screens are merged

In `studio/ui/pages/live.py`, change the three constants at the top:

```python
JOIN_PATH = "/join/"        # was "/visit.html?code="
JOIN_FORMAT = "?format="    # was "&format="
JOIN_ENTRY = ""             # was "/visit.html": the page that asks for a code
```

The QR code and the share links follow them. The audio link stays `/audio.html?code=`.

Done on 2026-12-11. Your router has no `/join/:code` route, so the cloud answers
`/join/<CODE>[?format=]` with a redirect to `/?code=<CODE>[&format=]`, which your JoinScreen
joins straight away. If you add a `/join/:code` route later, tell Sano so the redirect can go.

## Shared files: tell Sano before changing them

Both branches created these files independently, so each one conflicts on merge.

| File | Keep |
| --- | --- |
| `visit/index.html`, `visit/src/main.tsx`, `visit/src/App*`, your screens | Yours. |
| `visit/package.json` | Your dependencies. Add Sano's `vite-plugin-pwa` and the two scripts `test:engine` and `test:audio`. |
| `visit/vite.config.ts` | Your `react()` plus every block marked `[Sano]`: the `/api` proxy, the `audio.html` and `visit.html` inputs, and the service worker. |
| `visit/tsconfig*.json`, `visit/README.md`, `visit/.env.example` | Yours. Keep the `.ts` import extensions allowed. Mention `VITE_VISITX_API`; it replaces `VITE_API_BASE`. |
| `visit/package-lock.json` | Do not hand-merge it. Take yours, then run `npm install`. |

Sano's own areas, which you can leave untouched:

- `visit/src/engine/`, `visit/src/audio/`, `visit/src/visitor/`
- `visit/audio.html`, `visit/visit.html`, `visit/tests/`
- `cloud/`, `studio/`, `scripts/`, `docs/`

## Your merge steps

```bash
git fetch origin
git checkout teta/visit
git merge origin/main
# resolve the shared files as in the table above
cd visit
npm install
npm run build
```

Check that `npm run build` writes `dist/index.html`, `dist/audio.html` and `dist/visit.html`.
Then push your branch and open a pull request into `main`.
