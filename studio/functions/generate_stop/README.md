# generate_stop

This is the VisitX post-save Function for `visitx-stops`. When a stop is
`approved`, it plans sign, audio, and picture media, reuses a matching
SHA-256 cache entry from `visitx-media`, writes missing media rows, then marks
the stop `ready`.

## Configuration

Use Workpeg's Function environment configuration for non-secret values:

- `DRY_RUN=true` logs planned work and makes no HTTP or provider calls.
- `SIGN_PROVIDER=mock|upload|signapse`. Signapse intentionally stops with a
  clear error until its API documentation is supplied.
- `SIGN_PROVIDER=upload` expects a `sign_url` value on the approved stop. The
  current `visitx-stops` schema does not include that column, so add it only
  with a separately approved Studio data/UI change before selecting `upload`.
- `TTS_PROVIDER=mock` and `TTS_VOICE=mock-en-US`.
- `MEDIA_BASE_URL=https://media.example/...` for public, content-addressed
  media URLs in non-dry runs.

Never commit API keys. A future external provider must read its credential
from the Function environment or use `workpeg.vault` inside the Function.
The Workpeg dashboard `WORKPEG_PK` is never valid for Tables API calls.

Workpeg CDN cannot store sign video or audio because it refuses `.mp4` and
`.mp3`; its upload command also requires a publishing token that Functions do
not receive. Use external object storage or provider-hosted immutable URLs
for those files. The current mock URLs are deterministic placeholders.

## Error and retry behavior

On failure, the Function leaves `status` as `approved` and writes the message
to row metadata key `generation_error`; it clears that key on success. A
metadata write would normally call the hook again, so rows carrying that key
are skipped until a Retry generation control clears it and saves the approved
row again. The existing table schema has no `generation_error` data column;
metadata avoids an unapproved schema change while still gives the Studio retry
control a stable field to display.

## Register the post-save hook

1. Publish this Function under the `visitx` Peg namespace.
2. PATCH the `visitx-stops` table once with
   `{"post_save_hook":"custom.visitx:<published-version>"}`.
3. Do not attach hook names to row writes. The table-level hook runs for every
   future save, and processes only rows whose status is `approved`.

Post-save failures are asynchronous and appear in Workpeg Function invocation
logs. Inspect the published Function version in the Workpeg developer
dashboard. Local runs emit the same logging to the terminal or Docker logs.

## Local test

`workpeg function test` is deliberately offline. Its `test-token`
automatically enables dry-run mode, so this sample makes no provider or Tables
API request:

```powershell
C:\Users\mpano\AppData\Local\Python\pythoncore-3.14-64\Scripts\workpeg.exe function test . --phase post_save --payload sample-approved-stop.json
```

For Docker, start Docker Desktop, then run `workpeg function build` and
`workpeg function run --with docker` from this directory. The SDK test command
does not use Docker, so Docker validation is a separate build/run step.
