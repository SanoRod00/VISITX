# Phone v3 prototype (visitor PWA)

Phase 1 screens for the phone redesign, at 360 x 800 (shot at 2x). Not built yet: this is the
prototype for review.

- Prototype: `visit/prototype-phone-v3.html` + `visit/src/prototype/phone-v3/` (dev server only,
  not a build input). `cd visit; npx vite --port 5199`, then open
  `http://localhost:5199/prototype-phone-v3.html`. The picker at the top switches mode
  (keys 1-4). `N` sends the next cue, `C` toggles the reconnecting strip.
- Screenshots: `node docs/design/phone-v3/shoot.mjs` (global Playwright). It also writes
  `audit.json`: console errors, sideways overflow, targets under 44 px, text under 4.5:1.

| File prefix | Screen |
| --- | --- |
| `1-format` | Format choice: 2-column colour tiles |
| `2-tour-audio` | Tour tab, "Now on tour" bar with Play |
| `2-tour-sign-reconnecting` | Tour tab, sign thumbnail, reconnecting strip |
| `2-stop-open-audio`, `2-stop-open-sign` | The full stop, opened from the bar |
| `3-coming-up-preview` | A "Coming up" card opened as a preview |
| `4-ask-guide` | Reply cards and a typed message |
| `5-explore` | Published tours grouped by type |
| `6-settings` | Format, calm mode, text size, appearance |

Each comes as `-standard`, `-calm`, `-dark` and `-text200`; `-text200-end` is the same screen
scrolled to its end.
