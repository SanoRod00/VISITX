import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, TriangleAlert, X } from 'lucide-react';
import { fetchTour, TourNotFoundError } from '../api';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

// Lighter dots than the format colours, so they read on the dark green.
const CHIPS = [
  { label: 'Sign', dot: '#B79CFF' },
  { label: 'Audio', dot: '#8FB4FF' },
  { label: 'Pictures', dot: '#8FD3A8' },
  { label: 'Captions', dot: '#F2A541' },
  { label: 'Text', dot: '#CBD5E1' },
];

// V1. A QR code opens /?code=GOR1, which joins straight away.
export function JoinScreen() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { setTour } = useTour();
  const { format } = useSettings();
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
      navigate(format ? '/ready' : '/format');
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
    <main className="join">
      {/* Hills stretch to any width; the sun is separate so it stays round. */}
      <svg className="join-hills" aria-hidden="true" viewBox="0 0 390 360" preserveAspectRatio="none">
        <path d="M0 230 L70 150 L120 190 L190 90 L260 175 L310 130 L390 200 L390 360 L0 360 Z" fill="#14503C" />
        <path d="M0 290 L90 220 L160 260 L240 200 L320 250 L390 225 L390 360 L0 360 Z" fill="#1A6249" />
      </svg>
      <div className="join-inner">
        <span className="join-sun" aria-hidden="true" />

        <div className="join-top">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              <X size={22} strokeWidth={2.4} />
            </span>
            <span className="brand-name">VisitX</span>
          </div>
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
        </div>

        <form onSubmit={onSubmit} className="join-form" noValidate>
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
          {error && (
            <p id="join-error" className="join-error" role="alert">
              <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
              {error}
            </p>
          )}
          <button className="button button-amber button-large" type="submit" disabled={loading}>
            {loading ? 'Joining…' : 'Join tour'}
            {!loading && <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />}
          </button>
          <p className="join-hint">Or scan the QR code your guide shows you</p>
        </form>
      </div>
    </main>
  );
}
