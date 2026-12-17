import { useEffect, useRef, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { ArrowRight, Check, ChevronRight, Download, Image, TriangleAlert } from 'lucide-react';
import { ForestCutout } from '../components/ForestCutout';
import { FORMATS } from '../components/formats';
import { ProgressBar } from '../components/ProgressBar';
import { downloadPack } from '../engine';
import { useAnnounce } from '../state/announcer';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

// Small packs (picture, captions, text) are a few kB: "0.0 MB" would read as empty.
const toSize = (bytes: number) =>
  bytes >= 100_000 ? `${(bytes / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1000))} kB`;

// Packs already saved during this visit, so coming back here (from Know before you go or
// Settings) does not download again. Keyed by join code and format.
const savedPacks = new Map<string, number>();

// V3: saves the trip pack on the phone so the tour works without internet.
export function ReadyScreen() {
  const { format } = useSettings();
  const { joinCode, data, started, start } = useTour();
  const navigate = useNavigate();
  const announce = useAnnounce();
  const headingRef = useRef<HTMLHeadingElement>(null);

  const [loaded, setLoaded] = useState(0);
  const [total, setTotal] = useState(0);
  const [done, setDone] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!format || !joinCode) return;
    let cancelled = false;
    const key = `${joinCode}:${format}`;
    const saved = savedPacks.get(key);
    if (saved !== undefined && attempt === 0) {
      setLoaded(saved);
      setTotal(saved);
      setDone(true);
      setFailed(false);
      return;
    }
    setDone(false);
    setFailed(false);
    let packBytes = 0;
    downloadPack(joinCode, format, (l, t) => {
      packBytes = t;
      if (cancelled) return;
      setLoaded(l);
      setTotal(t);
    })
      .then(() => {
        savedPacks.set(key, packBytes);
        if (cancelled) return;
        setDone(true);
        announce('Ready. This tour now works without internet.');
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [format, joinCode, attempt, announce]);

  const title = done ? 'You’re ready' : 'Getting your tour ready';

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${title} · VisitX`;
  }, [title]);

  if (!data) return <Navigate to="/" replace />;
  if (!format) return <Navigate to="/format" replace />;

  const begin = () => {
    if (!started) start();
    // Phone v3: the tour opens on the full stop; closing it shows the Tour tab.
    navigate('/tour/stop');
  };

  const fmt = FORMATS.find((f) => f.id === format)!;
  const FormatIcon = fmt.icon;

  return (
    <div className="paper-page ready-page">
      <div className="paper-window ready-window">
        <div className="ready-band">
          <ForestCutout variant="ready" className="paper-art" />
        </div>

        <main className="ready-main">
          <span className="ready-badge" aria-hidden="true">
            {done ? <Check size={38} strokeWidth={2.8} /> : <Download size={34} strokeWidth={2.6} />}
          </span>
          <div className="ready-title">
            <h1 ref={headingRef} tabIndex={-1}>
              {title}
            </h1>
            {done && <p>Ready. This tour now works without internet.</p>}
            {!done && !failed && <p>Downloading your tour{total ? `, ${toSize(total)}` : ''}</p>}
          </div>

          {failed ? (
            <>
              <p className="error" role="alert">
                <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
                The download stopped. Check your connection.
              </p>
              <button className="button button-pill button-pill-light" onClick={() => setAttempt((a) => a + 1)}>
                Try again
              </button>
            </>
          ) : done ? (
            <>
              <div className="ready-stats">
                <div className="ready-stat" style={{ background: fmt.tint, color: fmt.color }}>
                  <FormatIcon aria-hidden="true" size={24} strokeWidth={2} />
                  <span className="ready-stat-value">{data.stops.length} stops</span>
                  <span className="ready-stat-label">
                    {format === 'sign' ? 'Sign language, with captions' : fmt.label}
                  </span>
                </div>
                <div className="ready-stat ready-stat-size">
                  <Download aria-hidden="true" size={24} strokeWidth={2} />
                  <span className="ready-stat-value">{toSize(total)}</span>
                  <span className="ready-stat-label">Saved for offline</span>
                </div>
              </div>
              <ProgressBar value={1} max={1} label="Download progress" />
            </>
          ) : (
            <ProgressBar value={loaded} max={total} label="Download progress" />
          )}

          <button className="ready-expect" onClick={() => navigate('/before')}>
            <span className="ready-expect-icon" aria-hidden="true">
              <Image size={22} strokeWidth={2} />
            </span>
            <span className="ready-expect-text">
              <span className="ready-expect-title">See what to expect</span>
              <span className="ready-expect-hint">Photos, noise and crowd levels, quiet space</span>
            </span>
            <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
          </button>

          <button className="button button-pill ready-start" onClick={begin} disabled={!done}>
            {started ? 'Back to the tour' : 'Start the tour'}
            <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />
          </button>
        </main>

        <div className="paper-side">
          <ForestCutout variant="wide" className="paper-art paper-art-wide" />
        </div>
      </div>
    </div>
  );
}
