# VisitX data layer (Workpeg Tables)

Seven tables, one per entity in [docs/SPEC.md](../docs/SPEC.md). Each table has a label that is
its table `namespace` and its `alias`. The tables belong to the `visitx` peg, and their
permission is `760`: the owner can do everything, staff can read and write, and guests
see nothing.

The tables and the demo seed are created by `SetupPage` in [ui/pages/setup.py](ui/pages/setup.py),
from a button a person presses. Running it twice is safe.

## Ids

Workpeg gives every row a numeric `id`, but VisitX keeps its own text id in a `ref`
column. The cloud SQLite `id` holds the same value. Links between tables store the other
row's `ref` in the column named in SPEC.md (`venue_id`, `tour_id`, `stop_id`,
`session_id`), so the cloud and Workpeg use the same ids.

## Tables

| Label | Columns (`*` required) |
|---|---|
| `visitx-venues` | `ref`*, `name`* |
| `visitx-tours` | `ref`*, `venue_id`*, `title`*, `join_code`*, `sign_language`, `visit_info`, `type` (museum, park, city-walk, event, other; blank shows as Other), `status` (draft, processing, review), `source_text`, `recording` |
| `visitx-stops` | `ref`*, `tour_id`*, `position`* (number), `title`*, `text`*, `simple_text`, `marker_id` (number), `status`* (draft, approved, ready), `picture_steps` (list of text), `audio_description`, `sign_text` (signed instead of `text` when set; it keys the sign media), `sensory_note`, `touch_note`, `audio_more` |
| `visitx-media` | `ref`*, `stop_id`*, `format`* (sign, audio, picture, captions, text), `url`*, `cache_hash`*, `bytes` (number), `created_at` (datetime) |
| `visitx-sessions` | `ref`*, `tour_id`*, `guide_token`* (unused: stays `pending`; the guide's authority is their Workpeg sign-in), `current_position` (number), `status`* (live, ended), `started_at` (datetime) |
| `visitx-replies` | `ref` (the cloud's reply id), `session_id`*, `visitor_id`*, `card_id`, `text`, `created_at` (datetime) |
| `visitx-stat-events` | `type`*, `venue_id`, `tour_id`, `format`, `stop_id`, `created_at` (datetime) |

The `status` and `format` columns use the `mutable_select` type and store the
lowercase value. `stat_events` uses the Workpeg row `id` instead of a `ref`. The replies `ref` is not required, because rows written before it was added have none; Setup adds the column to an older replies table.

## How this differs from SPEC.md

- `stops` also has `picture_steps` and `audio_description`, taken from
  `docs/demo/demo-tour.json`. SPEC.md's SQL does not have these columns yet.
- `replies` rows are collected from the cloud (`GET /api/v1/studio/replies`); their fields
  come from `POST /api/v1/tours/:code/live/replies`.
- Workpeg has no default values or unique constraints. The seed writes
  `sign_language` and `status` explicitly, and `join_code` uniqueness must be
  checked in code.

## Demo seed

The seed writes the venue `kigali-heritage-museum`, the tour `museum-highlights`
(join code `DEMO1`, sign language `asl`) and the stops `museum-highlights-1` to
`museum-highlights-4`. Every stop starts as `draft`. The stop text is copied into
`setup.py`, because a peg cannot read `docs/`, so keep both files the same.

The second demo tour, `HACK1` (`docs/demo/hack-venue.json`), is loaded by its own button:
venue `hackathon-venue`, tour `hackathon-room-tour` (sign language `bsl`), stops
`hackathon-room-tour-1` to `-4` with `sign_text`, `sensory_note`, `touch_note` and
`audio_more`. Its `[PLACEHOLDERS]` stay as written until edited on the Stops page.

## Tours made on the New tour page

`prepare_tour` needs two `visitx-tours` fields before its post-save hook can be
registered. The New tour page (`ui/pages/create.py`) adds them, and `recording`, the
first time "Create stops" runs, when they are missing (additive: no row changes). The
Function does not change the table schema.

| Field | Type | Purpose |
|---|---|---|
| `status` | `mutable_select` | `draft`, `processing`, `review`; saving `processing` starts preparation. |
| `source_text` | `text` | Source material used to prepare accessible draft stops. |
| `recording` | `text` | Drive file id of the recorded talk, in the "VisitX recordings" folder. |

Until the hook is approved, the page itself splits `source_text` into draft stops
(`<tour>-draft-N`, as the Function names them) and saves the tour as `review`. Setting
`HOOK_PREPARES = True` in `create.py` saves it as `processing` instead, and the Function
makes the stops. Older tours have no `status`; read it with `.get`.
