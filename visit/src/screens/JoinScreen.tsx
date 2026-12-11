import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { fetchTour, TourNotFoundError } from '../api';
import { Screen } from '../components/Screen';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

// V1. A QR code opens /?code=GOR1, which joins straight away.
export function JoinScreen() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { setTour } = useTour();
  const { format } = useSettings();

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
    <Screen title="Join your tour" subtitle="Scan the QR code from your guide, or type the tour code.">
      <form onSubmit={onSubmit} className="stack" noValidate>
        <label htmlFor="join-code" className="field-label">
          Tour code
        </label>
        <input
          id="join-code"
          className="input input-code"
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
          <p id="join-error" className="error" role="alert">
            {error}
          </p>
        )}
        <button className="button button-primary" type="submit" disabled={loading}>
          {loading ? 'Joining…' : 'Join tour'}
        </button>
      </form>
    </Screen>
  );
}
