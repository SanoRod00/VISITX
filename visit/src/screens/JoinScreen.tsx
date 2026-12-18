import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, ChevronRight, Compass, TriangleAlert, X } from 'lucide-react';
import { fetchTour, TourNotFoundError } from '../api';
import { ForestCutout } from '../components/ForestCutout';
import { FORMATS } from '../components/formats';
import { logEvent } from '../engine';
import { useTour } from '../state/tour';

// [Sano] Phone v3b: the five ways to follow, as small tiles in the Format screen's colours.
const SHORT: Record<string, string> = { sign: 'Sign', picture: 'Pictures', captions: 'Captions' };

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
    <main className="v3-page join-v3">
      {/* [Sano] Phone v3b: the forest as a cover, the brand on it. */}
      <div className="v3-cover">
        <ForestCutout variant="ready" className="v3-cover-art" />
        <div className="brand v3-brand">
          <span className="brand-mark" aria-hidden="true">
            <X size={20} strokeWidth={2.6} />
          </span>
          <span className="brand-name">VisitX</span>
        </div>
      </div>

      <div className="v3-body">
        <h1 ref={headingRef} tabIndex={-1}>
          Every visitor, every sense.
        </h1>
        <p className="tabpage-lede">
          Follow your guide in sign language, audio, pictures, large captions or plain text. No app to install.
        </p>

        <ul className="join-v3-formats" aria-label="Ways to follow the tour">
          {FORMATS.map((f) => {
            const Icon = f.icon;
            return (
              <li key={f.id} className={`is-${f.id}`}>
                <span className="join-v3-format-icon" aria-hidden="true">
                  <Icon size={20} strokeWidth={2} />
                </span>
                {SHORT[f.id] ?? f.label}
              </li>
            );
          })}
        </ul>

        {/* The code box is unchanged: same label, size, keyboard, wording and QR hint. */}
        <form onSubmit={onSubmit} className="join-form join-v3-form" noValidate>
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
          <button className="pill-button v3-wide" type="submit" disabled={loading}>
            {loading ? 'Joining…' : 'Join tour'}
            {!loading && <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />}
          </button>
          <p className="join-hint">Or scan the QR code your guide shows you</p>
        </form>

        <Link to="/explore" className="linkrow v3-card-link">
          <span className="v3-link-icon" aria-hidden="true">
            <Compass size={22} strokeWidth={2} />
          </span>
          <span className="v3-link-text">
            <span className="v3-link-title">Browse tours you can join</span>
            <span className="v3-link-hint">Museums, parks, city walks and events</span>
          </span>
          <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
        </Link>
      </div>
    </main>
  );
}
