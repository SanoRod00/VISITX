import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ChevronLeft, ChevronRight, MessageSquare, Settings, X } from 'lucide-react';
import { FORMATS } from '../components/formats';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { ConnectionStatus } from '../types';
import { AudioView } from './tour/AudioView';
import { CaptionsView } from './tour/CaptionsView';
import { PictureView } from './tour/PictureView';
import { pictureCount } from './tour/pictureGuide';
import { SignView } from './tour/SignView';
import { TextView } from './tour/TextView';

const STATUS_TEXT: Record<ConnectionStatus, string> = {
  live: 'Live',
  reconnecting: 'Reconnecting',
  offline: 'Offline',
};

function Status({ status }: { status: ConnectionStatus }) {
  return (
    <span className={`tour-status is-${status}`}>
      <span className="tour-status-dot" aria-hidden="true" />
      {STATUS_TEXT[status]}
    </span>
  );
}

// V4: same structure for every format, only the main area changes.
export function TourScreen() {
  const { format } = useSettings();
  const tour = useTour();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const firstStop = useRef(true);
  // Set while leaving, so the not-started guard below doesn't send the visitor to Join instead.
  const [leaving, setLeaving] = useState(false);
  // Picture guide only: which of the stop's pictures is showing.
  const [picture, setPicture] = useState({ position: tour.position, index: 0 });
  const [seenPosition, setSeenPosition] = useState(tour.position);
  // A stop change from outside (the guide, a rail tap) always starts at its first picture.
  if (seenPosition !== tour.position) {
    setSeenPosition(tour.position);
    if (picture.position !== tour.position) setPicture({ position: tour.position, index: 0 });
  }

  useEffect(() => {
    headingRef.current?.focus();
    if (tour.data) document.title = `${tour.data.tour.title} · VisitX`;
  }, [tour.data]);

  useEffect(() => {
    if (tour.ended) navigate('/end');
  }, [tour.ended, navigate]);

  // One soft, critically damped settle when the stop changes. Never in calm mode or with reduced motion.
  useEffect(() => {
    if (firstStop.current) {
      firstStop.current = false;
      return;
    }
    // The picture guide has its own crossfade.
    if (stageRef.current?.querySelector('.tour-media-picture')) return;
    const calmNow = document.documentElement.dataset.calm === 'true';
    if (calmNow || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    stageRef.current?.querySelectorAll('.tour-media, .tour-card').forEach((el) =>
      el.animate([{ transform: 'translateY(12px)', opacity: 0.5 }, { transform: 'none', opacity: 1 }], {
        duration: 420,
        easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
      }),
    );
  }, [tour.position]);

  if (leaving) return null;
  if (!tour.data || !tour.started) return <Navigate to="/" replace />;
  if (!format) return <Navigate to="/format" replace />;

  const stop = tour.currentStop;
  const stops = tour.data.stops;
  const total = stops.length;
  const fmt = FORMATS.find((f) => f.id === format)!;
  const FormatIcon = fmt.icon;

  // Moving on your own means you've stopped following the guide for now.
  const jumpTo = (position: number) => {
    if (tour.followGuide) tour.setFollowGuide(false);
    tour.goTo(position);
  };
  const step = (delta: number) => jumpTo(tour.position + delta);

  // Picture guide: Next and Back go through the stop's pictures before the stop changes.
  // Moving between pictures of the same stop leaves Follow the guide on.
  const pictureIndex = picture.position === tour.position ? picture.index : 0;
  const pictures = pictureCount(tour.joinCode, tour.position);
  const pictureStep = (delta: number) => {
    const index = pictureIndex + delta;
    if (index >= 0 && index < pictures) {
      setPicture({ position: tour.position, index });
      return;
    }
    const target = tour.position + delta;
    if (target < 1 || target > total) return;
    setPicture({ position: target, index: delta < 0 ? pictureCount(tour.joinCode, target) - 1 : 0 });
    jumpTo(target);
  };
  const isPicture = format === 'picture';
  const backDisabled = isPicture ? tour.position <= 1 && pictureIndex === 0 : tour.position <= 1;
  const nextDisabled = isPicture
    ? tour.position >= total && pictureIndex >= pictures - 1
    : tour.position >= total;

  // V9 is where a visit ends; the downloaded trip pack stays on the phone.
  const leaveTour = () => {
    setLeaving(true);
    tour.leave();
    navigate('/end');
  };

  // Shown in the stop card on a laptop; the phone shows the same facts at the top.
  const meta = (
    <div className="tour-card-meta" aria-hidden="true">
      <span>
        {tour.data.tour.title} · Stop {tour.position} of {total}
      </span>
      <Status status={tour.status} />
    </div>
  );
  const later = stops.filter((s) => s.position > tour.position).slice(0, 2);
  const upNext =
    later.length > 0 ? (
      <ul className="tour-upnext" aria-label="Coming up">
        {later.map((s) => (
          <li key={s.id}>
            <strong>Stop {s.position}</strong> · {s.title}
          </li>
        ))}
      </ul>
    ) : null;

  return (
    <div className="tour" data-format={format}>
      <div className="tour-shell">
        <nav className="tour-rail" aria-label="Stops">
          <button type="button" className="tour-rail-mark" onClick={leaveTour} aria-label="Leave the tour">
            <X aria-hidden="true" size={26} strokeWidth={2.6} />
          </button>
          <div className="tour-rail-stops">
            <ol>
              {stops.map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    className="tour-rail-stop"
                    onClick={() => jumpTo(s.position)}
                    aria-current={s.position === tour.position ? 'step' : undefined}
                    aria-label={`Stop ${s.position}: ${s.title}`}
                  >
                    {s.position}
                  </button>
                </li>
              ))}
            </ol>
            <Link to="/settings" className="tour-icon-link" aria-label="Settings">
              <Settings aria-hidden="true" size={20} strokeWidth={2} />
            </Link>
          </div>
        </nav>

        <div className="tour-body">
          <header className="tour-top">
            <button type="button" className="tour-icon-link tour-leave" onClick={leaveTour} aria-label="Leave the tour">
              <X aria-hidden="true" size={20} strokeWidth={2.4} />
            </button>
            <span className="tour-format">
              <FormatIcon aria-hidden="true" size={17} strokeWidth={2} />
              {fmt.label}
            </span>
            <Status status={tour.status} />
            <Link to="/settings" className="tour-icon-link" aria-label="Settings">
              <Settings aria-hidden="true" size={20} strokeWidth={2} />
            </Link>
          </header>

          <div className="tour-heading">
            <h1 ref={headingRef} tabIndex={-1}>
              {tour.data.tour.title}
            </h1>
            <p>
              Stop {tour.position} of {total}
            </p>
          </div>
          <div className="tour-steps" aria-hidden="true">
            {stops.map((s) => (
              <span key={s.id} className={s.position <= tour.position ? 'is-done' : undefined} />
            ))}
          </div>

          {!tour.followGuide && tour.guidePosition !== tour.position && (
            <div className="tour-banner">
              <p>The guide is at stop {tour.guidePosition}.</p>
              <button
                type="button"
                className="tour-pill-button"
                onClick={() => tour.setFollowGuide(true)}
              >
                Go there
              </button>
            </div>
          )}

          <div className="tour-stage" ref={stageRef}>
            {stop ? (
              <>
                {format === 'sign' && <SignView stop={stop} meta={meta} upNext={upNext} />}
                {format === 'audio' && <AudioView stop={stop} meta={meta} upNext={upNext} />}
                {format === 'picture' && (
                  <PictureView
                    stop={stop}
                    meta={meta}
                    upNext={upNext}
                    pictureIndex={pictureIndex}
                    stopCount={total}
                    onNext={() => !nextDisabled && pictureStep(1)}
                    onBack={() => !backDisabled && pictureStep(-1)}
                  />
                )}
                {format === 'captions' && <CaptionsView stop={stop} meta={meta} upNext={upNext} />}
                {format === 'text' && <TextView stop={stop} meta={meta} upNext={upNext} />}
              </>
            ) : (
              <section className="tour-card">
                <p className="tour-waiting">Waiting for the guide to start…</p>
              </section>
            )}

            <nav className="tour-controls" aria-label="Tour controls">
              <label className="tour-follow">
                <input
                  type="checkbox"
                  role="switch"
                  checked={tour.followGuide}
                  onChange={(e) => tour.setFollowGuide(e.target.checked)}
                />
                <span className="tour-follow-track" aria-hidden="true">
                  <span className="tour-follow-thumb" />
                </span>
                <span className="tour-follow-text">
                  Follow the guide
                  <span className="tour-follow-hint">Move to each stop when the guide does</span>
                </span>
              </label>
              <div className="tour-buttons">
                <button
                  className="tour-nav tour-nav-back"
                  onClick={() => (isPicture ? pictureStep(-1) : step(-1))}
                  disabled={backDisabled}
                >
                  <ChevronLeft aria-hidden="true" size={18} strokeWidth={2.2} />
                  Back
                </button>
                <Link to="/reply" className="tour-reply">
                  <MessageSquare aria-hidden="true" size={18} strokeWidth={2.2} />
                  Reply
                </Link>
                <button
                  className="tour-nav tour-nav-next"
                  onClick={() => (isPicture ? pictureStep(1) : step(1))}
                  disabled={nextDisabled}
                >
                  Next
                  <ChevronRight aria-hidden="true" size={18} strokeWidth={2.2} />
                </button>
              </div>
            </nav>
          </div>
        </div>
      </div>
    </div>
  );
}
