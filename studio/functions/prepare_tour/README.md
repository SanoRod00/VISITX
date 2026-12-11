# `prepare_tour`

Workpeg post-save Function for `visitx-tours`. It acts only when a tour is
saved with `status: processing` and a non-empty `source_text`. It creates
deterministic draft `visitx-stops` rows, then changes the tour to `review`.

Set `TEXT_AI_PROVIDER=mock` for deterministic, key-free output. `openai` and
`anthropic` accept their respective environment-only keys (default models
`gpt-4o-mini` and `claude-haiku-5-5`), retry one failure, validate strict JSON,
and fall back to mock. A fallback is never silent: the tour's metadata gets
`prepare_tour_warning: "AI unavailable, test stops used"` (cleared on a real
run) and the result carries the same `warning`.

Each draft stop has `title`, `text`, `simple_text`, `picture_steps`,
`audio_description`, `sign_text` (under 150 characters), `sensory_note`,
`touch_note` and `audio_more`, and no marker number. Mock stops fill the
notes with `[SENSORY NOTE: ...]` and `[TOUCH NOTE: ...]` placeholders to edit
on the Stops page. `workpeg` is intentionally a
clean failing stub until Workpeg confirms Functions can invoke Workpeg AI.

The Function stores an input SHA-256 and error in row metadata. Its status
change to `review` means its own post-save write cannot trigger generation
again. Clear `prepare_tour_error` before an explicit retry.

Run offline checks from this folder:

```powershell
python -m unittest discover -s tests -v
workpeg function test sample-processing-tour.json
```

Before registering the hook, Studio must add the documented `status` and
`source_text` fields to `visitx-tours`; this Function does not create or alter
table schemas.
