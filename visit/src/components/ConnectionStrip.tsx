import { useTour } from '../state/tour';

// A calm line above the "Now on tour" bar, only while something is not right. Text, not only colour.
export function ConnectionStrip() {
  const { status, everLive } = useTour();
  // The engine keeps trying by itself in both cases, and catches up on the stop when it is back.
  let text = '';
  if (status === 'offline' || (status === 'reconnecting' && everLive)) text = 'Reconnecting, you won’t miss a stop';
  else if (status === 'reconnecting') text = 'Waiting for your guide to start';
  return (
    <div role="status" className="strip-slot">
      {text && (
        <p className={`strip is-${status}`}>
          <span className="strip-dot" aria-hidden="true" />
          {text}
        </p>
      )}
    </div>
  );
}
