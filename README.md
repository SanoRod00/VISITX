# VisitX

VisitX is an accessible tourism platform. A venue prepares each tour once; every visitor gets
it in the format they choose (sign language video with captions, audio description, picture
guide, large captions or plain text). A guide taps Next and every visitor's phone follows.

The shared contract is [docs/SPEC.md](docs/SPEC.md). Read it before changing anything.

## How it fits together

| Part | Folder | Built with | Who uses it |
|---|---|---|---|
| Studio | `studio/` | Workpeg Peg (Python, compiled by the Workpeg SDK) | Venue staff and guides, inside Workpeg |
| Media generation | `studio/functions/generate_stop/` | Workpeg Function, post-save hook on `visitx-stops` | Runs by itself when a stop is approved |
| Cloud | `cloud/` | Python, FastAPI, SQLite, server-sent events | The Studio (signed in) and visitors' phones (public) |
| Visit | `visit/` | React PWA (Vite) | Visitors, with a join code and no account |

- The venue's data lives in the business's own Workpeg tables. The cloud never reads or writes
  them: the Studio publishes a public copy of each tour to the cloud, and sends live cues.
- Visitors' phones download the tour, then follow the live session over server-sent events,
  with a 2-second polling fallback.
- Visitors' replies wait on the cloud until the Studio collects them into `visitx-replies`.
- The Studio signs in to the cloud with Sign in with Workpeg. Until Workpeg registers our
  client, the cloud's dev-only sign-in is used.

## Folder ownership

| Folder | Owner |
|---|---|
| `studio/` | Claude Code |
| `studio/functions/` | Codex |
| `cloud/` | Codex |
| `visit/src/engine/` | Codex |
| `visit/src/screens/`, `visit/src/components/` | Teta (Copilot) |

Read each folder's instructions before changing it. `studio/AGENTS.md` overrides the root rules
inside `studio/`.

## Prerequisites

- Python 3.14.6 (use its full path if the Windows Store app aliases shadow `python`)
- Workpeg SDK 0.176.0 (`workpeg` command) for `studio/`
- Docker Desktop, to build and run the Workpeg Function locally
- Node.js 20 or newer and npm, for `visit/`
- ngrok with a reserved static domain, so phones and the Studio reach the cloud over HTTPS

## Studio

```powershell
cd studio
py -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File dev.ps1    # build + doctor, prints OK or FAIL
workpeg ui serve ui --fake-cloud                    # run it yourself: it asks for your password
```

Then open `https://visitx.dev.workpeg.com`. The Setup page creates the tables and loads the
demo tour. See `studio/DATA.md` for the tables.

## Cloud

Codex is building the Python cloud in `cloud/`; its run instructions will be in `cloud/`.
It serves `/api/v1/*`, the built visit site and demo media under `/media/`, all on one
origin. Secrets go in `cloud/.env`, which is never committed. The Node code still in `cloud/`
is a fallback only.

## Visit

```powershell
cd visit
npm install
npm run dev
```

## Rules everyone follows

- Never put keys in code, commits, logs or chat. Provider keys live in the Workpeg Function's
  secrets; `cloud/.env` holds only the sign-in client secret and server config.
- Every screen works with a screen reader, keeps animation minimal, and never flashes more than
  once per cue.
