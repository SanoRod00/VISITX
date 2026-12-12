import { useEffect, useRef, type PointerEvent, type ReactNode } from 'react';
import type { Stop } from '../../types';
import { Crossfade } from './Crossfade';
import { useTour } from '../../state/tour';
import { guidePictures, type GuidePicture } from './pictureGuide';
import { useStopMedia } from './useStopMedia';

type Props = {
  stop: Stop;
  meta: ReactNode;
  upNext: ReactNode;
  pictureIndex?: number;
  stopCount?: number;
  onNext?: () => void;
  onBack?: () => void;
};

const SWIPE_PX = 50;

export function PictureView({ stop, meta, upNext, pictureIndex = 0, stopCount, onNext, onBack }: Props) {
  const { url, loading } = useStopMedia(stop.id, 'picture');
  const swipeStart = useRef<{ x: number; y: number } | null>(null);
  const { joinCode } = useTour();

  // A stop without an entry shows its own picture, or the placeholder when it has none.
  const pictures: GuidePicture[] = guidePictures(joinCode, stop.position) ?? [
    { src: url ?? '', alt: stop.simpleText },
  ];
  const index = Math.min(pictureIndex, pictures.length - 1);
  const picture = pictures[index];
  // null asks the crossfade for the placeholder; undefined means still looking.
  const src = picture.src !== '' ? picture.src : loading ? undefined : null;

  // The current stop's pictures and the next stop's first, so Next never waits.
  useEffect(() => {
    const next = guidePictures(joinCode, stop.position + 1)?.[0];
    [...(guidePictures(joinCode, stop.position) ?? []), ...(next ? [next] : [])].forEach((p) => {
      new Image().src = p.src;
    });
  }, [joinCode, stop.position]);

  const onPointerDown = (e: PointerEvent) => {
    swipeStart.current = { x: e.clientX, y: e.clientY };
  };
  const onPointerUp = (e: PointerEvent) => {
    const start = swipeStart.current;
    swipeStart.current = null;
    if (!start) return;
    const dx = e.clientX - start.x;
    if (Math.abs(dx) < SWIPE_PX || Math.abs(dx) < Math.abs(e.clientY - start.y)) return;
    if (dx < 0) onNext?.();
    else onBack?.();
  };

  return (
    <>
      <section className="tour-media tour-media-picture" aria-label="Picture">
        <div
          className="picture-frame"
          onPointerDown={onPointerDown}
          onPointerUp={onPointerUp}
          onPointerCancel={() => (swipeStart.current = null)}
        >
          {src !== undefined && (
            <Crossfade
              itemKey={`${stop.id}-${index}`}
              item={picture}
              waitFor={src}
              className="picture-fade"
              render={(p, failed) =>
                failed ? (
                  <div className="picture-missing" role="img" aria-label={p.alt}>
                    <p>{p.alt}</p>
                  </div>
                ) : (
                  <img className="tour-picture" src={p.src} alt={p.alt} draggable={false} />
                )
              }
            />
          )}
        </div>
        {pictures.length > 1 && (
          <div className="picture-dots" aria-hidden="true">
            {pictures.map((p, i) => (
              <span key={p.src} className={i === index ? 'is-current' : undefined} />
            ))}
          </div>
        )}
        <p className="visually-hidden" aria-live="polite">
          Stop {stop.position}
          {stopCount ? ` of ${stopCount}` : ''}, picture {index + 1} of {pictures.length}
        </p>
      </section>
      <section className="tour-card" aria-label="This stop">
        {meta}
        <Crossfade
          itemKey={stop.id}
          item={stop}
          waitFor={src}
          className="picture-words"
          render={(s) => (
            <>
              <h2>{s.title}</h2>
              <ol className="tour-picture-steps">
                {(s.media.picture?.steps ?? [s.simpleText]).map((step, i) => (
                  <li key={i}>
                    <span className="tour-step-number" aria-hidden="true">
                      {i + 1}
                    </span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </>
          )}
        />
        {upNext}
      </section>
    </>
  );
}
