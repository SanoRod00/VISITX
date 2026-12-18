# Phone v3b (visitor PWA): Join, Ready, Know before you go, Alert and End

Screenshots of the built screens at 360 x 800 (1x), in standard and calm mode. The dark, 200% text
and 320 px sets go with the pull request, not here. Together with `docs/design/phone-v3/` this
covers the whole visitor app.

- Run: the cloud (`cloud/dev.ps1`) with TREK1 published, and `cd visit; npx vite --port 5199`.
- Shoot: `node docs/design/phone-v3b/shoot.mjs --out docs/design/phone-v3b --scale 1 --modes standard,calm`
  (global Playwright). The script plays the guide (live at stop 1), sends one alert, and holds
  or refuses the clips for Ready's loading and failed states.
- Other sets: `--modes dark,text200`, `--width 320`, `--scale 2`, `--out <folder>`.
- Audit: each run writes `audit-<width>.json`: console errors, a zoomed-out page, sideways
  overflow, text past the edge, a word split across two lines, targets under 44 px, text under
  4.5:1; on the alert also that the assertive live region says it, nothing animates and focus is
  on "I understand".

| File prefix | Screen |
| --- | --- |
| `1-join`, `1-join-error` | Join: forest cover, the five formats, the code box and QR hint, Browse tours |
| `2-ready`, `2-ready-loading`, `2-ready-failed` | Ready: the tour pack card, what to expect, Start |
| `3-before` | Know before you go: one card per area, levels as a word and a meter, quiet space |
| `4-alert` | Alert: full screen, solid red in every mode, one "I understand" |
| `5-end`, `5-end-rated` | End: the tour just done, the optional rating, Back to home, Find another tour |

`-end` files are the same screen scrolled to its end.
