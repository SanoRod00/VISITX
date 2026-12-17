import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CalendarDays, ChevronRight, Footprints, Landmark, MapPinned, Mountain, RotateCcw, type LucideIcon } from 'lucide-react';
import { fetchPublishedTours } from '../api';
import { useTour } from '../state/tour';
import type { PublishedTour, TourType } from '../types';

const GROUPS: { type: TourType; label: string; empty: string; icon: LucideIcon }[] = [
  { type: 'museum', label: 'Museums', empty: 'No museum tours yet.', icon: Landmark },
  { type: 'park', label: 'Parks and treks', empty: 'No park or trek tours yet.', icon: Mountain },
  { type: 'city-walk', label: 'City walks', empty: 'No city walks yet.', icon: Footprints },
  { type: 'event', label: 'Events', empty: 'No event tours yet.', icon: CalendarDays },
  { type: 'other', label: 'Other', empty: 'Nothing else yet.', icon: MapPinned },
];

type Load = { state: 'loading' } | { state: 'failed' } | { state: 'done'; tours: PublishedTour[] };

// Explore: every published tour, grouped by type (GET /api/v1/tours). Joining one goes through
// the Join screen, which asks for the format as usual.
export function ExploreScreen() {
  const tour = useTour();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    headingRef.current?.focus();
    document.title = 'Explore · VisitX';
  }, []);

  useEffect(() => {
    const abort = new AbortController();
    setLoad({ state: 'loading' });
    fetchPublishedTours(abort.signal)
      .then((tours) => setLoad({ state: 'done', tours }))
      .catch(() => !abort.signal.aborted && setLoad({ state: 'failed' }));
    return () => abort.abort();
  }, [attempt]);

  const current = tour.started ? tour.joinCode : '';
  const open = (code: string) => navigate(code === current ? '/tour' : `/?code=${encodeURIComponent(code)}`);

  return (
    <main className="tabpage">
      <header className="tabpage-head">
        <h1 ref={headingRef} tabIndex={-1}>
          Explore
        </h1>
        <p className="tabpage-lede">Tours you can join with VisitX.</p>
      </header>

      {load.state === 'loading' && (
        <p className="tabpage-muted tabpage-pad" role="status">
          Loading tours…
        </p>
      )}
      {load.state === 'failed' && (
        <div className="tabpage-pad tabpage-problem" role="alert">
          <p>We couldn’t load the tours. Check your internet and try again.</p>
          <button type="button" className="pill-button is-quiet" onClick={() => setAttempt((n) => n + 1)}>
            <RotateCcw aria-hidden="true" size={18} strokeWidth={2.2} />
            Try again
          </button>
        </div>
      )}
      {load.state === 'done' &&
        GROUPS.map((group) => {
          const tours = load.tours.filter((t) => t.type === group.type);
          // Other only appears when a tour needs it.
          if (group.type === 'other' && tours.length === 0) return null;
          const Icon = group.icon;
          return (
            <section key={group.type} className="tabpage-section" aria-labelledby={`explore-${group.type}`}>
              <h2 id={`explore-${group.type}`}>{group.label}</h2>
              {tours.length === 0 ? (
                <p className="tabpage-muted tabpage-pad explore-empty">{group.empty}</p>
              ) : (
                <ul className="tourlist">
                  {tours.map((t) => (
                    <li key={t.code}>
                      <button type="button" className="tourrow" onClick={() => open(t.code)}>
                        <span className={`tourrow-cover is-${group.type}`} aria-hidden="true">
                          <Icon size={26} strokeWidth={1.8} />
                        </span>
                        <span className="tourrow-text">
                          <span className="tourrow-title">{t.title}</span>
                          <span className="tourrow-venue">{t.venue}</span>
                          {t.code === current ? (
                            <span className="chip is-now">You’re on this tour</span>
                          ) : (
                            <span className="tourrow-code">Code {t.code}</span>
                          )}
                        </span>
                        <ChevronRight className="tourrow-go" aria-hidden="true" size={20} strokeWidth={2.2} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}

      {!tour.started && (
        <div className="tabpage-pad tabpage-back">
          <Link to="/" className="pill-button is-quiet">
            Back to Join
          </Link>
        </div>
      )}
    </main>
  );
}
