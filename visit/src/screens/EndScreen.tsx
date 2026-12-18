import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronRight, Compass, Frown, House, Meh, Smile, X } from 'lucide-react';
import { ForestCutout } from '../components/ForestCutout';
import { FORMATS } from '../components/formats';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

const RATINGS = [
  { id: 'good', label: 'Good', icon: Smile },
  { id: 'okay', label: 'Okay', icon: Meh },
  { id: 'not-good', label: 'Not good', icon: Frown },
];

const TITLE = 'Thank you for visiting.';

// V9. [Sano] Phone v3b: the Join cover, the tour just done (only while its details are still on
// the phone), the optional rating, Back to home and Find another tour.
export function EndScreen() {
  const [rated, setRated] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const { data } = useTour();
  const { format } = useSettings();
  const fmt = FORMATS.find((f) => f.id === format);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  const rate = (id: string) => {
    logEvent('rating', { rating: id });
    setRated(true);
  };

  const FormatIcon = fmt?.icon;

  return (
    <main className="v3-page end-v3">
      <div className="v3-cover is-short">
        <ForestCutout variant="ready" className="v3-cover-art" />
        <div className="brand v3-brand">
          <span className="brand-mark" aria-hidden="true">
            <X size={20} strokeWidth={2.6} />
          </span>
          <span className="brand-name">VisitX</span>
        </div>
      </div>

      <div className="v3-body">
        <span className="end-v3-badge" aria-hidden="true">
          <Check size={34} strokeWidth={2.8} />
        </span>
        <h1 ref={headingRef} tabIndex={-1}>
          {TITLE}
        </h1>

        {data && (
          <div className="end-v3-summary">
            {fmt && FormatIcon && (
              <span className={`pack-card-icon is-${fmt.id}`} aria-hidden="true">
                <FormatIcon size={22} strokeWidth={2} />
              </span>
            )}
            <span className="pack-card-text">
              <span className="end-v3-summary-title">{data.tour.title}</span>
              <span className="end-v3-summary-line">
                {data.tour.venue} · {data.stops.length} stops
              </span>
            </span>
          </div>
        )}

        {rated ? (
          <p className="end-v3-thanks" role="status">
            Thank you. Your answer helps the venue.
          </p>
        ) : (
          <fieldset className="end-v3-rating">
            <legend>How was your visit? This is optional.</legend>
            <div className="end-v3-rating-row">
              {RATINGS.map((r) => {
                const Icon = r.icon;
                return (
                  <button key={r.id} type="button" className={`end-v3-rate is-${r.id}`} onClick={() => rate(r.id)}>
                    <Icon aria-hidden="true" size={30} strokeWidth={2} />
                    {r.label}
                  </button>
                );
              })}
            </div>
          </fieldset>
        )}

        {/* Home is the Join screen: rejoin by code or QR, or join another tour. */}
        <Link to="/" className="pill-button v3-wide">
          <House aria-hidden="true" size={20} strokeWidth={2.4} />
          Back to home
        </Link>
        <Link to="/explore" className="linkrow v3-card-link">
          <span className="v3-link-icon" aria-hidden="true">
            <Compass size={22} strokeWidth={2} />
          </span>
          <span className="v3-link-text">
            <span className="v3-link-title">Find another tour</span>
            <span className="v3-link-hint">Explore tours you can join</span>
          </span>
          <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
        </Link>
      </div>
    </main>
  );
}
