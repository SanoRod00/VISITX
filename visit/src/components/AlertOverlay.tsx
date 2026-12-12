import { useEffect, useRef } from 'react';
import { TriangleAlert } from 'lucide-react';
import { useTour } from '../state/tour';

// V8: full screen, no strobing. Focus moves here so screen readers read it straight away.
export function AlertOverlay() {
  const { alert, dismissAlert } = useTour();
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (alert) buttonRef.current?.focus();
  }, [alert]);

  if (!alert) return null;

  return (
    <div className="alert-overlay" role="alertdialog" aria-modal="true" aria-labelledby="alert-title" aria-describedby="alert-message">
      <div className="alert-inner">
        <span className="alert-icon" aria-hidden="true">
          <TriangleAlert size={52} strokeWidth={2.2} />
        </span>
        <h2 id="alert-title">{alert.type === 'fire' ? 'Fire alarm' : 'Important alert'}</h2>
        <p id="alert-message" className="alert-message">
          {alert.message}
        </p>
        <button ref={buttonRef} className="alert-button" onClick={dismissAlert}>
          I understand
        </button>
      </div>
    </div>
  );
}
