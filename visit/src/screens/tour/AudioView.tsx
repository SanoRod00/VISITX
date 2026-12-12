import { useEffect, useRef, useState, type ChangeEvent, type ReactNode } from 'react';
import { Camera, MapPin, Pause, Play } from 'lucide-react';
import { speak, stopSpeaking } from '../../components/speak';
import { describePhoto, startMarkerGuide } from '../../engine';
import { useAnnounce } from '../../state/announcer';
import { useSettings } from '../../state/settings';
import { useTour } from '../../state/tour';
import type { Stop } from '../../types';
import { useStopMedia } from './useStopMedia';

// Bar heights from TourAudio.dc.html. Decoration only, and it never moves.
const WAVE = [14, 26, 40, 22, 48, 30, 56, 36, 24, 44, 28, 18, 38, 26, 46, 20, 30, 14, 24, 10];

type Props = { stop: Stop; meta: ReactNode; upNext: ReactNode };

// Voice first and linear: one big control, then the same words as text for the screen reader.
export function AudioView({ stop, meta, upNext }: Props) {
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
    <>
      <section className="tour-media tour-media-audio" aria-label="Audio">
        {url && <audio ref={audioRef} src={url} onEnded={() => setPlaying(false)} preload="auto" />}
        <button
          className="tour-play"
          onClick={playing ? pause : play}
          aria-label={playing ? `Pause ${stop.title}` : `Play ${stop.title}`}
        >
          {playing ? (
            <Pause aria-hidden="true" size={40} fill="currentColor" strokeWidth={0} />
          ) : (
            <Play aria-hidden="true" size={40} fill="currentColor" strokeWidth={0} />
          )}
        </button>
        <div className="tour-wave" aria-hidden="true">
          {WAVE.map((h, i) => (
            <span key={i} className={i >= 11 ? 'is-later' : undefined} style={{ height: h }} />
          ))}
        </div>
        <p className="tour-play-state">{playing ? 'Playing' : 'Paused'}</p>
      </section>

      <section className="tour-card" aria-label="This stop">
        {meta}
        <h2>{stop.title}</h2>
        <p>{stop.text}</p>
        {upNext}
      </section>

      <div className="tour-tools">
        <div className="tour-tool-row">
          <button className="tour-tool" onClick={toggleGuide} aria-pressed={guiding}>
            <MapPin aria-hidden="true" size={18} strokeWidth={2.2} />
            {guiding ? 'Stop finding' : 'Find exhibit'}
          </button>
          <label className="tour-tool">
            <Camera aria-hidden="true" size={18} strokeWidth={2.2} />
            {describing ? 'Describing…' : 'Describe'}
            <input
              type="file"
              accept="image/*"
              capture="environment"
              className="visually-hidden"
              aria-label="Describe what’s in front of me"
              onChange={onPhoto}
              disabled={describing}
            />
          </label>
        </div>
        {description && (
          <p className="tour-description" aria-live="polite">
            {description}
          </p>
        )}
      </div>
    </>
  );
}
