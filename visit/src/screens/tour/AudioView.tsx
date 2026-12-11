import { useEffect, useRef, useState, type ChangeEvent } from 'react';
import { speak, stopSpeaking } from '../../components/speak';
import { describePhoto, startMarkerGuide } from '../../engine';
import { useAnnounce } from '../../state/announcer';
import { useSettings } from '../../state/settings';
import { useTour } from '../../state/tour';
import type { Stop } from '../../types';
import { useStopMedia } from './useStopMedia';

// Voice first and linear: one big control, then the same words as text for the screen reader.
export function AudioView({ stop }: { stop: Stop }) {
  const { calm } = useSettings();
  const { goTo } = useTour();
  const announce = useAnnounce();
  const { url } = useStopMedia(stop.id, 'audio');
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [guiding, setGuiding] = useState(false);
  const [describing, setDescribing] = useState(false);
  const [description, setDescription] = useState('');
  const stopGuideRef = useRef<(() => void) | null>(null);

  const play = () => {
    if (url && audioRef.current) {
      audioRef.current.play().then(() => setPlaying(true)).catch(() => speakFallback());
    } else {
      speakFallback();
    }
  };

  // No audio file for this stop yet, so the phone reads the text aloud.
  const speakFallback = () => {
    setPlaying(true);
    speak(`${stop.title}. ${stop.text}`, () => setPlaying(false));
  };

  const pause = () => {
    audioRef.current?.pause();
    stopSpeaking();
    setPlaying(false);
  };

  // A new stop starts playing on its own, except in calm mode.
  useEffect(() => {
    pause();
    if (!calm) play();
    return () => stopSpeaking();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stop.id, url]);

  const toggleGuide = () => {
    if (guiding) {
      stopGuideRef.current?.();
      setGuiding(false);
      announce('Stopped finding the exhibit.');
      return;
    }
    setGuiding(true);
    stopGuideRef.current = startMarkerGuide({
      onSpeak: (text) => {
        speak(text);
        announce(text);
      },
      onArrive: (markerId) => {
        setGuiding(false);
        goTo(markerId);
      },
    });
  };

  const onPhoto = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setDescribing(true);
    announce('Describing your photo.');
    try {
      const text = await describePhoto(stop.id, file);
      setDescription(text);
      speak(text);
    } catch {
      setDescription('Sorry, I couldn’t describe that photo. Please try again.');
    } finally {
      setDescribing(false);
    }
  };

  return (
    <div className="stack audio-view">
      <h2 className="stop-title">{stop.title}</h2>
      {url && <audio ref={audioRef} src={url} onEnded={() => setPlaying(false)} preload="auto" />}
      <button
        className="button play-button"
        onClick={playing ? pause : play}
        aria-label={playing ? `Pause ${stop.title}` : `Play ${stop.title}`}
      >
        <span aria-hidden="true">{playing ? '❚❚' : '▶'}</span>
        <span>{playing ? 'Pause' : 'Play'}</span>
      </button>
      <p className="audio-text">{stop.text}</p>

      <div className="tool-row">
        <button className="button button-secondary" onClick={toggleGuide} aria-pressed={guiding}>
          {guiding ? 'Stop finding' : 'Find exhibit'}
        </button>
        <label className="button button-secondary file-button">
          {describing ? 'Describing…' : 'Describe what’s in front of me'}
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="visually-hidden"
            onChange={onPhoto}
            disabled={describing}
          />
        </label>
      </div>
      {description && (
        <p className="description" aria-live="polite">
          {description}
        </p>
      )}
    </div>
  );
}
