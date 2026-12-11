import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';

// Plain, semantic text only, so screen readers and braille displays read it cleanly.
export function TextView({ stop }: { stop: Stop }) {
  return (
    <article className="text-view">
      <h2>{stop.title}</h2>
      <p>{stop.text}</p>
      <LiveCaptions />
    </article>
  );
}
