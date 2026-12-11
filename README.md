# VisitX

VisitX is an accessible tourism platform. The shared contract is in [docs/SPEC.md](docs/SPEC.md).

## Prerequisites

- Node.js 20 or newer and npm
- Python 3.14.6 (use its full path if the Windows Store app aliases shadow `python`)
- Workpeg 0.176.0 for `studio/`

## Cloud API

```powershell
cd cloud
Copy-Item .env.example .env
npm install
npm run seed
npm run dev
```

The API runs at `http://localhost:4000`; its health endpoint is `GET /api/health`.

## Visit app

```powershell
cd visit
Copy-Item .env.example .env
npm install
npm run dev
```

The Vite app calls `VITE_API_BASE` (default `http://localhost:4000`) and displays the health result.

## Studio

```powershell
cd studio
C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pip install -r requirements.txt
workpeg doctor
```

For this session, use `C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\Scripts\workpeg.exe` if a newly opened shell is not available yet.

## Folder ownership

- `studio/` — Claude Code
- `cloud/` — Codex
- `visit/src/screens/` and `visit/src/components/` — Copilot
- `visit/src/engine/` — Codex

Read each folder’s instructions before making changes. In particular, `studio/AGENTS.md` overrides root rules within `studio/`.
