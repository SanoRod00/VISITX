import { useTour } from '../state/tour';
import type { ConnectionStatus } from '../types';

// The strip shows while the link is down: offline, or reconnecting after the guide's session was
// live. Before the guide starts, "reconnecting" only means waiting, and the headers say so.
export function linkDown(status: ConnectionStatus, everLive: boolean): boolean {
  return status === 'offline' || (status === 'reconnecting' && everLive);
}

// One calm line above the "Now on tour" bar, only while the link is down; the headers say
// "Reconnecting…" at the same time. The engine keeps trying and catches up on the stop by itself.
export function ConnectionStrip() {
  const { status, everLive } = useTour();
  const down = linkDown(status, everLive);
  return (
    <div role="status" className="strip-slot">
      {down && (
        <p className={`strip is-${status}`}>
          <span className="strip-dot" aria-hidden="true" />
          Reconnecting… you won’t miss a stop
        </p>
      )}
    </div>
  );
}
