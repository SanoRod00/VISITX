import { useNavigate } from 'react-router-dom';
import { Pause, Play } from 'lucide-react';
import { useStopMedia } from '../screens/tour/useStopMedia';
import { usePlayer } from '../state/player';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import { FORMATS } from './formats';

function SignThumb({ stopId }: { stopId: string }) {
  const { calm } = useSettings();
  const { url } = useStopMedia(stopId, 'sign');
  const still = calm || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!url) return null;
  // Decoration: the full video, with captions, is one tap away. Still in calm mode.
  return <video key={url} src={still ? `${url}#t=0.5` : url} muted playsInline loop autoPlay={!still} preload="metadata" />;
}

// "Now on tour": the stop this phone is on, docked above the tabs. Tapping it opens the full stop.
export function NowBar() {
  const { format } = useSettings();
  const { currentStop, data, position } = useTour();
  const player = usePlayer();
  const navigate = useNavigate();
  if (!currentStop || !data || !format) return null;
  const total = data.stops.length;
  const fmt = FORMATS.find((f) => f.id === format)!;
  const Icon = fmt.icon;

  return (
    <section className="nowbar" aria-label="Now on tour">
      <button type="button" className="nowbar-open" onClick={() => navigate('/tour/stop')}>
        <span className="nowbar-thumb" style={{ background: fmt.color }} aria-hidden="true">
          <Icon size={22} strokeWidth={2.2} />
          {format === 'sign' && <SignThumb stopId={currentStop.id} />}
        </span>
        <span className="nowbar-text">
          <span className="nowbar-stop">
            Stop {position} of {total}
          </span>
          <span className="nowbar-title">{currentStop.title}</span>
        </span>
        <span className="visually-hidden">, open the stop</span>
      </button>
      {format === 'audio' && (
        <button
          type="button"
          className="nowbar-play"
          onClick={player.toggle}
          aria-label={player.playing ? `Pause ${currentStop.title}` : `Play ${currentStop.title}`}
        >
          {player.playing ? (
            <Pause aria-hidden="true" size={22} fill="currentColor" strokeWidth={0} />
          ) : (
            <Play aria-hidden="true" size={22} fill="currentColor" strokeWidth={0} />
          )}
        </button>
      )}
      <span className="nowbar-progress" aria-hidden="true">
        <span style={{ width: `${(position / total) * 100}%` }} />
      </span>
    </section>
  );
}
