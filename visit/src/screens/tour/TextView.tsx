import type { ReactNode } from 'react';
import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';

type Props = { stop: Stop; meta: ReactNode; upNext: ReactNode };

// Plain, semantic text only, so screen readers and braille displays read it cleanly.
export function TextView({ stop, meta, upNext }: Props) {
  return (
    <>
      <article className="tour-media tour-media-words">
        <h2>{stop.title}</h2>
        <p>{stop.text}</p>
      </article>
      <section className="tour-card">
        {meta}
        <LiveCaptions variant="panel" />
        {upNext}
      </section>
    </>
  );
}
