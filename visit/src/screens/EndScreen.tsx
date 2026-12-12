import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Frown, House, Meh, Smile, X } from 'lucide-react';
import { ForestCutout } from '../components/ForestCutout';
import { logEvent } from '../engine';

const RATINGS = [
  { id: 'good', label: 'Good', icon: Smile },
  { id: 'okay', label: 'Okay', icon: Meh },
  { id: 'not-good', label: 'Not good', icon: Frown },
];

const TITLE = 'Thank you for visiting.';

// V9: same paper layout and glass card as Join.
export function EndScreen() {
  const [rated, setRated] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  const rate = (id: string) => {
    logEvent('rating', { rating: id });
    setRated(true);
  };

  return (
    <main className="paper-page">
      <ForestCutout variant="tall" className="paper-art paper-art-phone" />
      <div className="paper-window">
        <div className="join-panel">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              <X size={20} strokeWidth={2.6} />
            </span>
            <span className="brand-name">VisitX</span>
          </div>

          <div className="join-card end-card">
            <h1 ref={headingRef} tabIndex={-1}>
              {TITLE}
            </h1>
            {rated ? (
              <p className="end-thanks" role="status">
                Thank you. Your answer helps the venue.
              </p>
            ) : (
              <fieldset className="end-rating">
                <legend>How was your visit? This is optional.</legend>
                <div className="end-rating-row">
                  {RATINGS.map((r) => {
                    const Icon = r.icon;
                    return (
                      <button key={r.id} className="end-rate" onClick={() => rate(r.id)}>
                        <Icon aria-hidden="true" size={30} strokeWidth={2} />
                        {r.label}
                      </button>
                    );
                  })}
                </div>
              </fieldset>
            )}
            {/* Home is the Join screen: rejoin by code or QR, or join another tour. */}
            <Link to="/" className="button button-pill end-home">
              <House aria-hidden="true" size={20} strokeWidth={2.4} />
              Back to home
            </Link>
          </div>
        </div>
        <div className="paper-side">
          <ForestCutout variant="wide" className="paper-art paper-art-wide" />
        </div>
      </div>
    </main>
  );
}
