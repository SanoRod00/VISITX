# VisitX Visit

The tourist app for VisitX: join a tour, choose how to receive information, and follow the guide in sign language, audio, a picture guide, large captions or plain text.

## Run it

```bash
cd visit
npm install
npm run dev
```

Open the address it prints and type the tour code **GOR1**.

To open it on your phone, run `npm run dev -- --host` and open the "Network" address on a phone connected to the same Wi-Fi.

## Mock mode

Until Sano's server and engine are ready, the app uses mock data and mock engine hooks:

- `src/mocks/data.ts`: the demo gorilla trek tour (4 stops)
- `src/mocks/engine.ts`: the engine hooks, with the same names and signatures as the plan
- `src/engine.ts`: the one line to change when the real engine lands
- `src/config.ts`: set `VITE_USE_MOCKS=false` and `VITE_API_BASE` in `visit/.env` to use the real API

While testing on a tour screen, you can play the guide from the browser console:

```js
visitx.cue(3)                  // move everyone to stop 3
visitx.caption('Hello')        // send a live caption
visitx.alert()                 // fire alert
visitx.offline(); visitx.online()
visitx.end()                   // end the tour
```

## Screens

| Screen | File |
| --- | --- |
| V1 Join | `src/screens/JoinScreen.tsx` |
| V2 Choose your format | `src/screens/FormatScreen.tsx` |
| V3 Getting ready | `src/screens/ReadyScreen.tsx` |
| V4 Tour (all five formats) | `src/screens/TourScreen.tsx` and `src/screens/tour/` |
| V5 Reply | `src/screens/ReplyScreen.tsx` |
| V6 Settings | `src/screens/SettingsScreen.tsx` |
| V7 Know before you go | `src/screens/KnowBeforeScreen.tsx` |
| V8 Alert | `src/components/AlertOverlay.tsx` |
| V9 End of tour | `src/screens/EndScreen.tsx` |
