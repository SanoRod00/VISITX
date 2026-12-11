import { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { formatLabel } from '../components/formats';
import { ProgressBar } from '../components/ProgressBar';
import { Screen } from '../components/Screen';
import { downloadPack } from '../engine';
import { useAnnounce } from '../state/announcer';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

const toMb = (bytes: number) => `${(bytes / 1_000_000).toFixed(1)} MB`;

// V3: saves the trip pack on the phone so the tour works without internet.
export function ReadyScreen() {
  const { format } = useSettings();
  const { joinCode, data, started, start } = useTour();
  const navigate = useNavigate();
  const announce = useAnnounce();

  const [loaded, setLoaded] = useState(0);
  const [total, setTotal] = useState(0);
  const [done, setDone] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!format || !joinCode) return;
    let cancelled = false;
    setDone(false);
    setFailed(false);
    downloadPack(joinCode, format, (l, t) => {
      if (cancelled) return;
      setLoaded(l);
      setTotal(t);
    })
      .then(() => {
        if (cancelled) return;
        setDone(true);
        announce('Ready. This tour now works without internet.');
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [format, joinCode, attempt, announce]);

  if (!data) return <Navigate to="/" replace />;
  if (!format) return <Navigate to="/format" replace />;

  const begin = () => {
    if (!started) start();
    navigate('/tour');
  };

  return (
    <Screen
      title={done ? 'You’re ready' : 'Getting your tour ready'}
      subtitle={`${data.tour.title} · ${formatLabel(format)}`}
      footer={
        <button className="button button-primary" onClick={begin} disabled={!done}>
          {started ? 'Back to the tour' : 'Start the tour'}
        </button>
      }
    >
      <div className="stack">
        {failed ? (
          <>
            <p className="error" role="alert">
              The download stopped. Check your connection.
            </p>
            <button className="button button-secondary" onClick={() => setAttempt((a) => a + 1)}>
              Try again
            </button>
          </>
        ) : done ? (
          <p className="lead">Ready. This tour now works without internet.</p>
        ) : (
          <>
            <p className="lead">Downloading your tour{total ? `, ${toMb(total)}` : ''}</p>
            <ProgressBar value={loaded} max={total} label="Download progress" />
          </>
        )}

        <button className="button button-secondary" onClick={() => navigate('/before')}>
          See what to expect
        </button>
      </div>
    </Screen>
  );
}
