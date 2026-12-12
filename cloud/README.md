# VisitX cloud

The VisitX public and Studio API is a Python FastAPI service. Its contract is
in [docs/SPEC.md](../docs/SPEC.md); it never reads Workpeg tables or stores
media-provider keys.

## Development

```powershell
C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\dev.ps1 cert    # once: a mkcert certificate for localhost in cloud/certs/
.\dev.ps1         # serves https://localhost:8787
.\dev.ps1 tunnel  # the same, and ALSO http://127.0.0.1:8788 (local only) for a tunnel
```

For phones: run `.\dev.ps1 tunnel`, then in a second window `ngrok http 8788`, and paste
ngrok's https address into **Public address** on the Studio's Live page. One process serves
both ports, so a cue sent from the Studio (8787) reaches phones on the tunnel (8788).

The Studio page is https, so the cloud serves https too: `dev.ps1 cert` runs
`mkcert -install` and writes `certs/localhost.pem` and `certs/localhost-key.pem`
(gitignored). `.\dev.ps1 test` runs the tests, which start their own plain
http server.

Set a unique `VISITX_SECRET` in `.env`; it is required even for local runs.
The service serves generated demo media from `/media/` using `cloud/media/`, and the built
visit site at `/` (run `npm run build` in `visit/` first; `VISIT_DIST` points elsewhere).
Any path that is not a file in `visit/dist`, `/api/` or `/media/` gets `index.html`, so
`https://localhost:8787/join/DEMO1` opens the visit app.

The former Node files remain temporarily as an unmodified fallback during the
Python migration and are not used by the FastAPI command above.
