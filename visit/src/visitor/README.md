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

## The journey (shared with the audio guide)

`journey.ts` (`useJourney`) and `Progress.tsx` are used by this page and by `src/audio`:

- **Progress:** one numbered step per stop, done, current and coming; on the first live stop,
  "Your guide moves the tour. Your phone follows."
- **Look back and ahead:** small Previous stop / Next stop buttons during a live tour. While
  the visitor reads another stop, "Back to live stop" shows; the guide's next cue brings them
  back by itself.
- **Before the start:** "Waiting for your guide to start" with the tour title. **After End
  tour:** "Tour finished. Thank you for visiting" and the list of stops.
- **Self-guided:** with no live session, "Explore the stops yourself" lets the visitor move
  through every stop. If the guide starts meanwhile, the page follows the guide.
