import type { Stop } from '../../types';
import { LiveCaptions } from './LiveCaptions';

export function CaptionsView({ stop }: { stop: Stop }) {
  return (
    <div className="stack">
      <h2 className="stop-title">{stop.title}</h2>
      <p className="captions-text is-huge">{stop.text}</p>
      <LiveCaptions large />
    </div>
  );
}
