import { useEffect, useRef } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { ConnectionStatus } from '../types';
import { AudioView } from './tour/AudioView';
import { CaptionsView } from './tour/CaptionsView';
import { PictureView } from './tour/PictureView';
import { SignView } from './tour/SignView';
import { TextView } from './tour/TextView';

const STATUS_TEXT: Record<ConnectionStatus, string> = {
  live: 'Live',
  reconnecting: 'Reconnecting',
  offline: 'Offline',
};

// V4: same structure for every format, only the main area changes.
export function TourScreen() {
  const { format } = useSettings();
  const tour = useTour();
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

  const stop = tour.currentStop;
  const total = tour.data.stops.length;

  // Moving on your own means you've stopped following the guide for now.
  const step = (delta: number) => {
    if (tour.followGuide) tour.setFollowGuide(false);
    tour.goTo(tour.position + delta);
  };

  return (
    <div className="tour">
      <header className="tour-bar">
        <div className="tour-bar-text">
          <h1 ref={headingRef} tabIndex={-1} className="tour-title">
            {tour.data.tour.title}
          </h1>
          <p className="tour-progress">
            Stop {tour.position} of {total}
          </p>
        </div>
        <p className={`status status-${tour.status}`}>
          <span className="status-dot" aria-hidden="true" />
          <span>{STATUS_TEXT[tour.status]}</span>
        </p>
        <Link to="/settings" className="icon-button" aria-label="Settings">
          <span aria-hidden="true">⚙</span>
        </Link>
      </header>

      {!tour.followGuide && tour.guidePosition !== tour.position && (
        <div className="guide-banner">
          <p>The guide is at stop {tour.guidePosition}.</p>
          <button className="button button-secondary button-small" onClick={() => tour.setFollowGuide(true)}>
            Go there
          </button>
        </div>
      )}

      <main className="tour-main">
        {stop ? (
          <>
            {format === 'sign' && <SignView stop={stop} />}
            {format === 'audio' && <AudioView stop={stop} />}
            {format === 'picture' && <PictureView stop={stop} />}
            {format === 'captions' && <CaptionsView stop={stop} />}
            {format === 'text' && <TextView stop={stop} />}
          </>
        ) : (
          <p className="lead">Waiting for the guide to start…</p>
        )}
        <label className="switch-row follow-toggle">
          <input
            type="checkbox"
            role="switch"
            checked={tour.followGuide}
            onChange={(e) => tour.setFollowGuide(e.target.checked)}
          />
          <span>
            <span className="switch-label">Follow the guide</span>
            <span className="switch-hint">Move to each stop when the guide does</span>
          </span>
        </label>
      </main>

      <nav className="tour-controls" aria-label="Tour controls">
        <button className="button button-secondary" onClick={() => step(-1)} disabled={tour.position <= 1}>
          Back
        </button>
        <Link to="/reply" className="button button-primary">
          Reply
        </Link>
        <button className="button button-secondary" onClick={() => step(1)} disabled={tour.position >= total}>
          Next
        </button>
      </nav>
    </div>
  );
}
