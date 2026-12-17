import { useRef, type ReactNode } from 'react';
import { Hand, RotateCcw } from 'lucide-react';
import { useSettings } from '../../state/settings';
import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';
import { useStopMedia } from './useStopMedia';

type Props = { stop: Stop; meta: ReactNode; upNext: ReactNode };

export function SignView({ stop, meta, upNext }: Props) {
  const { calm } = useSettings();
  const { url, loading } = useStopMedia(stop.id, 'sign');
  const videoRef = useRef<HTMLVideoElement>(null);
  // [Sano] No language name: the tour's signLanguage is not confirmed against the clips (the
  // provider signs BSL by default), and a visitor must never be told a language we haven't checked.

  const replay = () => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = 0;
    video.play().catch(() => {});
  };

  return (
    <>
      <section className="tour-media tour-media-sign" aria-label="Sign language video">
        <span className="tour-media-tag">
          <span className="tour-media-tag-phone">Signing</span>
          <span className="tour-media-tag-wide">
            <Hand aria-hidden="true" size={18} strokeWidth={2} /> Sign language
          </span>
        </span>
        {url ? (
          <video
            key={url}
            ref={videoRef}
            className="tour-video"
            src={url}
            controls
            playsInline
            muted
            autoPlay={!calm}
            aria-label={`Sign language video: ${stop.title}`}
          />
        ) : (
          <div className="tour-media-empty">
            {loading ? 'Loading the signing video…' : 'The signing video isn’t ready yet. The captions below say the same thing.'}
          </div>
        )}
        {url && (
          <button className="tour-replay" onClick={replay} aria-label="Replay the signing">
            <RotateCcw aria-hidden="true" size={20} strokeWidth={2.2} />
          </button>
        )}
        <LiveCaptions variant="pill" />
      </section>

      {/* The stop text sits next to the video so place names the avatar fingerspells are always readable. */}
      <section className="tour-card" aria-label="This stop">
        {meta}
        <h2>{stop.title}</h2>
        <p>{stop.text}</p>
        {upNext}
      </section>
    </>
  );
}
