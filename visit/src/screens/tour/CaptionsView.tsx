import type { ReactNode } from 'react';
import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';

type Props = { stop: Stop; meta: ReactNode; upNext: ReactNode };

// The stop text in very large type is the main panel; live captions follow in the card.
export function CaptionsView({ stop, meta, upNext }: Props) {
  return (
    <>
      <section className="tour-media tour-media-words is-huge" aria-label="This stop">
        <h2>{stop.title}</h2>
        <p>{stop.text}</p>
      </section>
      <section className="tour-card">
        {meta}
        <LiveCaptions variant="panel" large />
        {upNext}
      </section>
    </>
  );
}
