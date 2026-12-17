# Phone v3 (visitor PWA)

Screenshots of the built visitor app at 360 x 800 (1x), in standard and calm mode. The
dark, 200% text and 320 px sets are attached to the pull request, not kept here.

- Run: the cloud (`cloud/dev.ps1`) with DEMO1 published, and `cd visit; npx vite --port 5199`.
- Shoot: `node docs/design/phone-v3/shoot.mjs --out docs/design/phone-v3 --scale 1 --modes standard,calm`
  (global Playwright). The script plays the guide (live at stop 2) so no one has to start a tour,
  and cuts the link for the reconnecting shot.
- Other sets: `--modes dark,text200`, `--width 320`, `--scale 2`, `--out <folder>`.
- Audit: each run writes `audit-<width>.json`: console errors, a zoomed-out page, sideways
  overflow, text past the edge, targets under 44 px, text under 4.5:1, and the end of the page
  or a focused field left under the "Now on tour" bar and tabs.

| File prefix | Screen |
| --- | --- |
| `1-format` | Format choice: colour tiles |
| `2-tour-audio` | Tour tab, "Now on tour" bar with Play |
| `2-tour-sign-reconnecting` | Tour tab, sign thumbnail, reconnecting strip |
| `2-stop-open-audio`, `2-stop-open-sign` | The full stop, opened from the bar |
| `3-coming-up-preview` | A "Coming up" card opened as a preview |
| `4-ask-guide` | Reply cards and a typed message |
| `5-explore` | Published tours grouped by type |
| `6-settings` | Format, calm mode, text size, appearance, leave |
