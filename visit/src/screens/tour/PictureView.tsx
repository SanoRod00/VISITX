import type { ReactNode } from 'react';
import type { Stop } from '../../types';
import { useStopMedia } from './useStopMedia';

type Props = { stop: Stop; meta: ReactNode; upNext: ReactNode };

export function PictureView({ stop, meta, upNext }: Props) {
  const { url } = useStopMedia(stop.id, 'picture');
  const steps = stop.media.picture?.steps ?? [stop.simpleText];

  return (
    <>
      {url && (
        <section className="tour-media tour-media-picture" aria-label="Picture">
          <img className="tour-picture" src={url} alt={stop.simpleText} />
        </section>
      )}
      <section className="tour-card" aria-label="This stop">
        {meta}
        <h2>{stop.title}</h2>
        <ol className="tour-picture-steps">
          {steps.map((step, i) => (
            <li key={i}>
              <span className="tour-step-number" aria-hidden="true">
                {i + 1}
              </span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
        {upNext}
      </section>
    </>
  );
}
