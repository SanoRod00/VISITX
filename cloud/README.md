# VisitX cloud

The VisitX public and Studio API is a Python FastAPI service. Its contract is
in [docs/SPEC.md](../docs/SPEC.md); it never reads Workpeg tables or stores
media-provider keys.

## Development

```powershell
C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\uvicorn.exe app.main:create_app --factory --host 127.0.0.1 --port 8787
```

Set a unique `VISITX_SECRET` in `.env`; it is required even for local runs.
The service serves generated demo media from `/media/` using `cloud/media/`.

The former Node files remain temporarily as an unmodified fallback during the
Python migration and are not used by the FastAPI command above.
