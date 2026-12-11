import type { Stop } from '../../types';
import { useStopMedia } from './useStopMedia';

export function PictureView({ stop }: { stop: Stop }) {
  const { url } = useStopMedia(stop.id, 'picture');
  const steps = stop.media.picture?.steps ?? [stop.simpleText];

  return (
    <div className="stack picture-view">
      <h2 className="stop-title">{stop.title}</h2>
      {url && <img className="picture-card" src={url} alt={stop.simpleText} />}
      <ol className="picture-steps">
        {steps.map((step, i) => (
          <li key={i}>
            <span className="step-number" aria-hidden="true">
              {i + 1}
            </span>
            <span>{step}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
