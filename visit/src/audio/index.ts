// The blind visitor's audio guide: import AudioGuide into a screen
// (README.md beside this file). The parts are exported for reuse.
export { AudioGuide, type AudioGuideProps, type Reader } from "./AudioGuide.tsx";
export { Earcons } from "./earcons.ts";
export { Keepalive, type MediaButtons } from "./keepalive.ts";
export { forVisitors, stopScript, type StopScript } from "./script.ts";
export {
  MAX_RATE, MIN_RATE, Speaker, pickVoice, sentences, speechSupported, type SpeakerState,
} from "./speech.ts";
