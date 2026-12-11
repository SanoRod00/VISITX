import { useRef } from 'react';
import { useSettings } from '../../state/settings';
import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';
import { useStopMedia } from './useStopMedia';

export function SignView({ stop }: { stop: Stop }) {
  const { calm } = useSettings();
  const { url, loading } = useStopMedia(stop.id, 'sign');
  const videoRef = useRef<HTMLVideoElement>(null);

  const replay = () => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = 0;
    video.play().catch(() => {});
  };

  return (
    <div className="stack">
      <h2 className="stop-title">{stop.title}</h2>
      {url ? (
        <video
          key={url}
          ref={videoRef}
          className="sign-video"
          src={url}
          controls
          playsInline
          muted
          autoPlay={!calm}
          aria-label={`Sign language video: ${stop.title}`}
        />
      ) : (
        <div className="media-placeholder">
          {loading ? 'Loading the signing video…' : 'The signing video isn’t ready yet. The captions below say the same thing.'}
        </div>
      )}
      {/* Captions sit under the video so place names the avatar fingerspells are always readable. */}
      <p className="captions-text">{stop.text}</p>
      {url && (
        <button className="button button-secondary" onClick={replay}>
          Replay the signing
        </button>
      )}
      <LiveCaptions />
    </div>
  );
}
