import { useEffect, useRef } from 'react';
import { Link, Navigate, Outlet, useNavigate } from 'react-router-dom';
import { ChevronRight, Info } from 'lucide-react';
import { linkDown } from '../components/ConnectionStrip';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { Stop } from '../types';
import { guidePictures } from './tour/pictureGuide';

const IMAGE = /\.(svg|png|jpe?g|webp|avif|gif)(\?|#|$)/i;

// A stop's first picture for its "Coming up" card: the picture guide's photo, or the stop's own
// picture when it is an image. Decorative: the card's words say the same.
export function stopPicture(joinCode: string, stop: Stop): string | null {
  const guide = guidePictures(joinCode, stop.position)?.[0]?.src;
  if (guide) return guide;
  const own = stop.media.picture?.url;
  return own && IMAGE.test(own) ? own : null;
}

const LIVE_TEXT = {
  live: 'Live with your guide',
  reconnecting: 'Reconnecting…',
  waiting: 'Waiting for your guide to start',
};

// The Tour tab: where you are, what's coming up, and every stop. The "Now on tour" bar below opens
// the full stop (/tour/stop); a card or a row opens a preview (/tour/preview/:position).
export function TourHomeScreen() {
  const tour = useTour();
  const { format } = useSettings();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus();
    if (tour.data) document.title = `${tour.data.tour.title} · VisitX`;
  }, [tour.data]);

  useEffect(() => {
    if (tour.ended) navigate('/end');
  }, [tour.ended, navigate]);

  if (!tour.data || !tour.started) return <Navigate to="/" replace />;
  if (!format) return <Navigate to="/format" replace />;

  const stops = tour.data.stops;
  const later = stops.filter((s) => s.position > tour.position);
  // Says "Reconnecting…" exactly while the strip above the bar shows.
  const liveKey: keyof typeof LIVE_TEXT = linkDown(tour.status, tour.everLive)
    ? 'reconnecting'
    : tour.status === 'live'
      ? 'live'
      : 'waiting';

  return (
    <main className="tabpage">
      <header className="tabpage-head">
        <p className="tabpage-eyebrow">{tour.data.tour.venue}</p>
        <h1 ref={headingRef} tabIndex={-1}>
          {tour.data.tour.title}
        </h1>
        <p className={`tourhome-live is-${liveKey}`}>
          <span className="tourhome-live-dot" aria-hidden="true" />
          {LIVE_TEXT[liveKey]}
        </p>
      </header>

      <section className="tabpage-section" aria-labelledby="coming-up">
        <h2 id="coming-up">Coming up</h2>
        {later.length > 0 ? (
          <ul className="shelf">
            {later.map((s) => {
              const src = stopPicture(tour.joinCode, s);
              return (
                <li key={s.id}>
                  <Link className="upcard" to={`/tour/preview/${s.position}`}>
                    {src ? (
                      <img src={src} alt="" loading="lazy" />
                    ) : (
                      <span className="upcard-blank" aria-hidden="true">
                        {s.position}
                      </span>
                    )}
                    <span className="upcard-stop">Stop {s.position}</span>
                    <span className="upcard-title">{s.title}</span>
                    <span className="visually-hidden">, preview</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="tabpage-muted">This is the last stop.</p>
        )}
      </section>

      <section className="tabpage-section" aria-labelledby="all-stops">
        <h2 id="all-stops">All stops</h2>
        <ol className="stoplist">
          {stops.map((s) => {
            const here = s.position === tour.position;
            const state = s.position < tour.position ? 'Done' : here ? 'Now' : null;
            return (
              <li key={s.id}>
                <Link
                  className="stoprow"
                  to={here ? '/tour/stop' : `/tour/preview/${s.position}`}
                  aria-current={here ? 'step' : undefined}
                >
                  <span className="stoprow-num" aria-hidden="true">
                    {s.position}
                  </span>
                  <span className="stoprow-title">
                    <span className="visually-hidden">Stop {s.position}: </span>
                    {s.title}
                  </span>
                  {state && <span className={`chip is-${state.toLowerCase()}`}>{state}</span>}
                </Link>
              </li>
            );
          })}
        </ol>
      </section>

      {tour.data.visitInfo && (
        <section className="tabpage-section">
          <Link className="linkrow" to="/before">
            <Info aria-hidden="true" size={22} strokeWidth={2.1} />
            <span>Know before you go</span>
            <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
          </Link>
        </section>
      )}

      <Outlet />
    </main>
  );
}
