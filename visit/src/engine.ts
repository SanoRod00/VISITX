// Screens import the engine only from here. The real engine (src/engine/,
// through src/engine/adapter.ts) by default; Teta's mocks only when
// VITE_USE_MOCKS=true. docs/INTEGRATION.md.
import { USE_MOCKS } from './config';
import * as mock from './mocks/engine';
import * as real from './engine/adapter';

export type { SessionHandlers } from './mocks/engine';

const impl = USE_MOCKS ? mock : real;

export const downloadPack = impl.downloadPack;
export const getStopMedia = impl.getStopMedia;
export const joinSession = impl.joinSession;
export const sendReply = impl.sendReply;
export const startMarkerGuide = impl.startMarkerGuide;
export const describePhoto = impl.describePhoto;
export const logEvent = impl.logEvent;
// Screen effects with no cloud part: the same in both.
export const cueFlash = mock.cueFlash;
export const enableSoundAlerts = mock.enableSoundAlerts;
