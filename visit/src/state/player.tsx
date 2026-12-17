import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { speak, stopSpeaking } from '../components/speak';
import { getStopMedia } from '../engine';
import { useSettings } from './settings';
import { useTour } from './tour';

// The audio format's one player. It lives above the screens, so a stop keeps playing while the
// visitor moves between tabs, and the "Now on tour" bar and the full stop share one Play button.
type PlayerValue = {
  playing: boolean;
  play: () => void;
  pause: () => void;
  toggle: () => void;
};

const PlayerContext = createContext<PlayerValue | null>(null);

export function PlayerProvider({ children }: { children: ReactNode }) {
  const { format, calm } = useSettings();
  const { started, currentStop } = useTour();
  const audioRef = useRef<HTMLAudioElement>(null);
  const [url, setUrl] = useState<string | null>(null);
  // The stop whose file lookup has finished, so autoplay never speaks before the file arrives.
  const [lookedUp, setLookedUp] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const active = started && format === 'audio' && currentStop !== null;
  const stopId = active ? currentStop.id : null;
  const words = currentStop ? `${currentStop.title}. ${currentStop.text}` : '';

  // No audio file for this stop yet, so the phone reads the text aloud.
  const speakFallback = () => {
    setPlaying(true);
    speak(words, () => setPlaying(false));
  };

  const play = () => {
    if (!active) return;
    const audio = audioRef.current;
    if (url && audio) {
      audio.play().then(() => setPlaying(true)).catch(() => speakFallback());
    } else {
      speakFallback();
    }
  };

  const pause = () => {
    audioRef.current?.pause();
    stopSpeaking();
    setPlaying(false);
  };

  useEffect(() => {
    let cancelled = false;
    setUrl(null);
    if (!stopId) return;
    getStopMedia(stopId, 'audio')
      .then((u) => !cancelled && setUrl(u))
      .catch(() => !cancelled && setUrl(null))
      .finally(() => !cancelled && setLookedUp(stopId));
    return () => {
      cancelled = true;
    };
  }, [stopId]);

  // A new stop starts playing on its own, except in calm mode.
  const ready = stopId !== null && lookedUp === stopId;
  useEffect(() => {
    pause();
    if (ready && !calm) play();
    return () => stopSpeaking();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stopId, ready]);

  return (
    <PlayerContext.Provider value={{ playing, play, pause, toggle: () => (playing ? pause() : play()) }}>
      {children}
      {active && url && <audio ref={audioRef} src={url} onEnded={() => setPlaying(false)} preload="auto" />}
    </PlayerContext.Provider>
  );
}

export function usePlayer() {
  const ctx = useContext(PlayerContext);
  if (!ctx) throw new Error('usePlayer must be inside PlayerProvider');
  return ctx;
}
