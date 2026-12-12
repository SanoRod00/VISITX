# Visitor page (fallback)

`visit.html?code=<CODE>[&format=sign|captions|text]`: a visitor page on its own, until the
visit app's `/join` route replaces it. Owned with `src/engine` and `src/audio`.

- Joins with the engine (`followTour`) and follows the guide's Next live.
- Four big buttons: **Sign video**, **Large captions**, **Text**, **Audio**. Audio (and
  `?format=audio`) opens `/audio.html?code=<CODE>`. `?format=` skips the picker.
- Sign video: the stop's clip with captions under it, or captions and "Signed video coming
  soon" when the stop has none. Large captions: `simpleText` (else `text`) at 200%. Text: the
  full `text`.
- Each stop: the sensory note first, as a heads-up; the guide's live caption and alerts; the
  reply cards; a status line (`role="status"`). A new stop is announced once in a hidden
  live region.
- Writer's notes (`CHECK:`) and `[PLACEHOLDER]` sentences are never shown (`forVisitors`).
