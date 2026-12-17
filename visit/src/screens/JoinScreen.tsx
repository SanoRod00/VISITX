import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, TriangleAlert, X } from 'lucide-react';
import { fetchTour, TourNotFoundError } from '../api';
import { ForestCutout } from '../components/ForestCutout';
import { logEvent } from '../engine';
import { useTour } from '../state/tour';

const CHIPS = [
  { label: 'Sign', dot: '#5B21B6' },
  { label: 'Audio', dot: '#1D4ED8' },
  { label: 'Pictures', dot: '#1F6B43' },
  { label: 'Captions', dot: '#9A4A06' },
  { label: 'Text', dot: '#334155' },
];

// V1. A QR code opens /?code=GOR1, which joins straight away.
export function JoinScreen() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { setTour } = useTour();
  const headingRef = useRef<HTMLHeadingElement>(null);

  const [code, setCode] = useState(params.get('code') ?? '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const join = async (joinCode: string) => {
    if (!joinCode.trim()) {
      setError('Please type the code your guide gave you.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const data = await fetchTour(joinCode);
      setTour(joinCode.trim().toUpperCase(), data);
      logEvent('join', { tourId: data.tour.id });
      // Always confirm the format: a saved one is pre-selected, so it is one tap.
      navigate('/format');
    } catch (e) {
      setError(
        e instanceof TourNotFoundError
          ? "We couldn't find that tour. Check the code."
          : "We couldn't connect. Check your internet and try again.",
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = 'Join your tour · VisitX';
  }, []);

  useEffect(() => {
    const fromQr = params.get('code');
    if (fromQr) join(fromQr);
    // Only on first load, when the page was opened from a QR code.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    join(code);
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

          <div className="join-card">
            <div className="join-intro">
              <h1 ref={headingRef} tabIndex={-1}>
                Every visitor, every sense.
              </h1>
              <p>Follow your guide in sign language, audio, pictures, large captions or plain text. No app to install.</p>
            </div>
            <ul className="join-chips">
              {CHIPS.map((c) => (
                <li key={c.label}>
                  <span className="chip-dot" style={{ background: c.dot }} aria-hidden="true" />
                  {c.label}
                </li>
              ))}
            </ul>

            <form onSubmit={onSubmit} className="join-form" noValidate>
              <div className="join-field">
                <label htmlFor="join-code" className="join-label">
                  Tour code
                </label>
                <input
                  id="join-code"
                  className="join-input"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  autoComplete="off"
                  autoCapitalize="characters"
                  spellCheck={false}
                  placeholder="e.g. GOR1"
                  aria-invalid={error ? true : undefined}
                  aria-describedby={error ? 'join-error' : undefined}
                />
              </div>
              {error && (
                <p id="join-error" className="error" role="alert">
                  <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
                  {error}
                </p>
              )}
              <button className="button button-pill" type="submit" disabled={loading}>
                {loading ? 'Joining…' : 'Join tour'}
                {!loading && <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />}
              </button>
              <p className="join-hint">Or scan the QR code your guide shows you</p>
              <p className="join-hint">
                <Link to="/explore" className="join-explore">
                  Browse tours you can join
                </Link>
              </p>
            </form>
          </div>
        </div>
        <div className="paper-side">
          <ForestCutout variant="wide" className="paper-art paper-art-wide" />
        </div>
      </div>
    </main>
  );
}
