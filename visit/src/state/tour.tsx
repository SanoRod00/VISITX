import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { cueFlash, enableSoundAlerts, joinSession, logEvent } from '../engine';
import type { AlertMessage, ConnectionStatus, Stop, TourResponse } from '../types';
import { useAnnounce } from './announcer';
import { useSettings } from './settings';

type TourContextValue = {
  joinCode: string;
  data: TourResponse | null;
  setTour: (joinCode: string, data: TourResponse) => void;
  started: boolean;
  start: () => void;
  leave: () => void;
  // The stop the guide is on, and the stop this visitor is looking at.
  guidePosition: number;
  position: number;
  goTo: (position: number) => void;
  followGuide: boolean;
  setFollowGuide: (follow: boolean) => void;
  status: ConnectionStatus;
  // True once the guide's live session has said hello, so "reconnecting" before then
  // means "waiting for the guide to start", not a lost connection.
  everLive: boolean;
  captions: string[];
  alert: AlertMessage | null;
  dismissAlert: () => void;
  ended: boolean;
  currentStop: Stop | null;
};

const TourContext = createContext<TourContextValue | null>(null);

export function TourProvider({ children }: { children: ReactNode }) {
  const { calm, soundAlerts, format } = useSettings();
  const announce = useAnnounce();

  const [joinCode, setJoinCode] = useState('');
  const [data, setData] = useState<TourResponse | null>(null);
  const [started, setStarted] = useState(false);
  const [guidePosition, setGuidePosition] = useState(1);
  const [position, setPosition] = useState(1);
  const [followGuide, setFollowGuideState] = useState(true);
  const [status, setStatus] = useState<ConnectionStatus>('reconnecting');
  const [everLive, setEverLive] = useState(false);
  const [captions, setCaptions] = useState<string[]>([]);
  const [alert, setAlert] = useState<AlertMessage | null>(null);
  const [ended, setEnded] = useState(false);

  // Session callbacks outlive renders, so they read the latest values through refs.
  const followRef = useRef(followGuide);
  const calmRef = useRef(calm);
  const stops = data?.stops ?? [];
  const stopsRef = useRef(stops);

  useEffect(() => {
    followRef.current = followGuide;
    calmRef.current = calm;
    stopsRef.current = data?.stops ?? [];
  }, [followGuide, calm, data]);

  const stopAt = (pos: number) => stops.find((s) => s.position === pos) ?? null;

  const announceStop = (pos: number) => {
    const stop = stopsRef.current.find((s) => s.position === pos);
    if (stop) announce(`Now at stop ${pos}, ${stop.title}`);
  };

  useEffect(() => {
    if (!started || !data) return;
    const sessionId = data.sessionId ?? data.tour.id;

    const leave = joinSession(sessionId, {
      onStatus: (next) => {
        setStatus(next);
        if (next === 'live') setEverLive(true);
      },
      onHello: ({ position: pos }) => {
        setEverLive(true);
        setGuidePosition(pos);
        if (followRef.current) setPosition(pos);
      },
      onCue: ({ position: pos }) => {
        setEverLive(true);
        setGuidePosition(pos);
        if (!followRef.current) return;
        setPosition(pos);
        cueFlash({ calm: calmRef.current });
        announceStop(pos);
        logEvent('stop_view', { position: pos });
      },
      onCaption: ({ text, final }) => {
        if (final) setCaptions((c) => [...c.slice(-19), text]);
      },
      // [Sano] AlertOverlay vibrates when any alert appears (this one or a sound alert).
      onAlert: (a) => setAlert(a),
      onEnd: () => setEnded(true),
    }, { format }); // [Sano] the guide's Live page counts phones by format

    return leave;
    // announceStop only reads refs, so it doesn't need to restart the session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [started, data, format]);

  useEffect(() => {
    if (!started || !soundAlerts) return;
    return enableSoundAlerts(() =>
      setAlert({ type: 'fire', message: 'A fire alarm may be sounding. Look for staff and follow them to the exit.' }),
    );
  }, [started, soundAlerts]);

  const value: TourContextValue = {
    joinCode,
    data,
    setTour: (code, tourData) => {
      setJoinCode(code);
      setData(tourData);
      setStarted(false);
      setEnded(false);
      setEverLive(false);
      setCaptions([]);
      setPosition(1);
      setGuidePosition(1);
    },
    started,
    start: () => setStarted(true),
    // Closes the live session (the effect above cleans up when started turns off).
    leave: () => {
      setStarted(false);
      setEnded(false);
      setCaptions([]);
      setFollowGuideState(true);
    },
    guidePosition,
    position,
    goTo: (pos) => {
      if (!stopAt(pos)) return;
      setPosition(pos);
      announceStop(pos);
      logEvent('stop_view', { position: pos });
    },
    followGuide,
    setFollowGuide: (follow) => {
      setFollowGuideState(follow);
      if (follow) {
        setPosition(guidePosition);
        announceStop(guidePosition);
      }
    },
    status,
    everLive,
    captions,
    alert,
    dismissAlert: () => setAlert(null),
    ended,
    currentStop: stopAt(position),
  };

  return <TourContext.Provider value={value}>{children}</TourContext.Provider>;
}

export function useTour() {
  const ctx = useContext(TourContext);
  if (!ctx) throw new Error('useTour must be inside TourProvider');
  return ctx;
}
