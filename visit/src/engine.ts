// Screens import the engine only from here. The real engine (src/engine/,
// through src/engine/adapter.ts) by default; Teta's mocks only when
// VITE_USE_MOCKS=true. docs/INTEGRATION.md.
import { USE_MOCKS } from './config';
import * as mock from './mocks/engine';
import * as real from './engine/adapter';
import type { Format } from './types';

export type { SessionHandlers } from './mocks/engine';

const impl = USE_MOCKS ? mock : real;

export const downloadPack = impl.downloadPack;
export const getStopMedia = impl.getStopMedia;
// [Sano] The real engine also takes the visitor's format (the guide's count by
// format); the mocks have no use for it.
export const joinSession = (
  sessionId: string,
  handlers: mock.SessionHandlers,
  options: { format?: Format | null } = {},
): (() => void) =>
  USE_MOCKS ? mock.joinSession(sessionId, handlers) : real.joinSession(sessionId, handlers, options);
export const sendReply = impl.sendReply;
export const startMarkerGuide = impl.startMarkerGuide;
export const describePhoto = impl.describePhoto;
export const logEvent = impl.logEvent;
// Screen effects with no cloud part: the same in both.
export const cueFlash = mock.cueFlash;
export const enableSoundAlerts = mock.enableSoundAlerts;
