# Audio guide (`src/audio`)

The audio guide for blind and low-vision visitors, as one React component,
`AudioGuide`. It runs on its own at `/audio.html?code=DEMO1`, and the
**Audio** format screen can show the same component.

## Use it in the format screen

```tsx
import { AudioGuide } from "../audio/index.ts";

export function AudioFormatScreen({ joinCode }: { joinCode: string }) {
  return <AudioGuide joinCode={joinCode} />;
}
```

That is all a screen needs. `AudioGuide` does the rest itself:

- follows the tour with the engine (`followTour`);
- sends its own reply cards (`sendReply`);
- styles itself (`audio.css`, imported by the component).

| Prop | Default | Meaning |
| --- | --- | --- |
| `joinCode` | required | The tour's join code, as typed or from `?code=` |
| `api` | the engine's `DEFAULT_API` (`/api/v1`, same origin) | Another cloud, for tests |
| `lang` | `"en"` | The language the stops are written in; it picks the voice |

### Rules for the screen around it

- **One per page.** Each `AudioGuide` follows the tour, speaks and holds
  a Wake Lock. When the visitor leaves the Audio format, unmount it: that
  stops speech and releases the Wake Lock.
- **Let it own the page.** It renders a `<main>` and an `<h1>` (the tour
  title). Put it where the screen's main content goes, without another
  `<main>` or `<h1>` around it. Back and format links can go outside it.
- **No second live region for the stop.** `AudioGuide` already announces
  each stop once. Another `aria-live` for the stop would make a screen
  reader say it twice.
- **Don't speak or play sound from the screen.** Two voices at once are
  hard to follow. A new cue already cancels the guide's own speech.
- **Keep "Tap to start listening" reachable.** Browsers only allow
  speech, sound, the Wake Lock and earphone buttons after a person's tap,
  so this first button must stay.

## What the visitor gets

- **On each new stop:**
  1. a two-note rising chime;
  2. one 200 ms vibration, where supported;
  3. "Stop N of M. Title.";
  4. the audio description (or the stop text when there is none);
  5. the touch note, when there is one.

  Speech goes one sentence at a time, so Chrome's cut-off after about
  15 seconds never applies.
- **Controls:**
  - Pause or Resume.
  - Replay stop.
  - Slower and Faster: speed 0.8 to 1.3, remembered on the phone.
  - More detail: reads `audioMore`; hidden when the stop has none.
- **Earphones:** play/pause pauses and resumes; next or previous track
  replays the stop. This works through a silent loop and the Media
  Session API.
- **Sounds:** a soft tick when a reply is sent, a low tone when the
  connection is lost, and a bright tone when it is back.
- **Who reads aloud:**
  - *VisitX* (the default) speaks; the live region announces only
    "Stop N: title".
  - *My screen reader*: VisitX stays silent, and the live region carries
    the full description for TalkBack or VoiceOver to read.
- **Reply cards:**
  - "Please describe again", which also replays the stop at once.
  - "I need help moving".
  - "Can I touch it?".

  Each send has its own Idempotency-Key, so a retry is never sent twice.

## Parts you can reuse

`index.ts` also exports these parts, for other screens:

| Part | What it does |
| --- | --- |
| `Speaker`, `pickVoice`, `sentences` | Speech, one sentence at a time |
| `Earcons` | The sounds |
| `Keepalive` | Wake Lock, the silent loop and the Media Session |
| `stopScript` | What is said for a stop |

Each part needs the person's tap before it can start, as above.

## Tests

`npm run test:audio` checks the parts that run without a browser:

- the stop script;
- how text is split into sentences;
- how the voice is chosen.

The speech, sound, Wake Lock and earphone buttons can only be checked on a
real device.

## The journey

The guide shares `src/visitor/journey.ts` and `Progress.tsx` with the visitor page: the
numbered progress steps, Previous stop / Next stop (the stop is read aloud, without the cue
sound), "Back to live stop", the waiting and finished screens, and the self-guided mode when no
guide is live. A cue from the guide always returns to the live stop with its earcon.
