# Phone v3b prototype: the remaining visitor screens

Phase 1 for extending phone v3 to Join, Ready, Know before you go, Alert and End, so the whole
visitor app is one product. 360 x 800 at 1x; the full 2x set goes with the pull request. Not built
yet: this is the prototype for review.

- Prototype: `visit/prototype-phone-v3b.html` + `visit/src/prototype/phone-v3b/` (dev server only,
  not a build input). `cd visit; npx vite --port 5199`, then open
  `http://localhost:5199/prototype-phone-v3b.html`. The picker at the top switches mode (keys 1-4);
  `A` shows the alert. Query: `screen=join|ready|before|end`, `state=error|loading|failed|rated`,
  `alert=1`.
- Screenshots: `node docs/design/phone-v3b/shoot-prototype.mjs --out docs/design/phone-v3b --scale 1`
  (global Playwright). It also writes `audit-prototype-360.json`, with the v3 audit.

| File prefix | Screen |
| --- | --- |
| `1-join`, `1-join-error` | Join: forest cover, the five formats, today's code box and QR hint, Browse tours |
| `2-ready-loading`, `2-ready` | Ready: the tour pack card (format, stops, progress, size), what to expect, Start |
| `3-before` | Know before you go: one card per area, levels as a word and a meter, quiet space |
| `4-alert` | Alert: full screen, solid red in every mode, one "I understand" at the bottom |
| `5-end`, `5-end-rated` | End: the tour you did, the optional rating, Back to home, Find another tour |

Each comes as `-standard`, `-calm`, `-dark` and `-text200`; `-end` is the same screen scrolled to
its end.
