import { useState } from 'react';
import { Screen } from '../components/Screen';
import { logEvent } from '../engine';

const RATINGS = [
  { id: 'good', label: 'Good', icon: '😊' },
  { id: 'okay', label: 'Okay', icon: '😐' },
  { id: 'not-good', label: 'Not good', icon: '🙁' },
];

// V9
export function EndScreen() {
  const [rated, setRated] = useState(false);

  const rate = (id: string) => {
    logEvent('rating', { rating: id });
    setRated(true);
  };

  return (
    <Screen title="Thank you for visiting" subtitle="We hope you enjoyed the tour.">
      {rated ? (
        <p className="lead" role="status">
          Thank you. Your answer helps the venue.
        </p>
      ) : (
        <fieldset className="stack">
          <legend className="lead">How was your visit? (optional)</legend>
          <div className="rating-row">
            {RATINGS.map((r) => (
              <button key={r.id} className="reply-card" onClick={() => rate(r.id)}>
                <span className="reply-icon" aria-hidden="true">
                  {r.icon}
                </span>
                <span>{r.label}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}
    </Screen>
  );
}
