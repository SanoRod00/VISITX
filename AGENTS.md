# VisitX agent rules

- Work in one assigned folder at a time and respect folder ownership.
- Follow [docs/SPEC.md](docs/SPEC.md) as the shared contract.
- Never commit secrets. Read keys only from environment variables: `cloud/.env` locally (never
  committed), Function secrets inside Workpeg.
- Never put keys in code, commits, logs or chat. Provider keys live in the Workpeg Function's
  secrets. `cloud/.env` holds only the sign-in client secret and server config and is never committed.
- In `studio/`, always follow `studio/AGENTS.md`; Workpeg rules win there.
- Keep animations minimal and never flash more than once per cue.
- Keep every change screen-reader friendly.
