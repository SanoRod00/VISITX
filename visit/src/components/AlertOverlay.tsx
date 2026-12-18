import { useEffect, useRef } from 'react';
import { TriangleAlert } from 'lucide-react';
import { useTour } from '../state/tour';

// V8: full screen, no strobing. Focus moves here so screen readers read it straight away.
// [Sano] Phone v3b: solid red in every mode, nothing moves or flashes, one "I understand" at the
// bottom. An assertive live region (always in the page, so it is heard the moment it fills) says
// it at once, and the phone vibrates once where it can.
export function AlertOverlay() {
  const { alert, dismissAlert } = useTour();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const title = alert?.type === 'fire' ? 'Fire alarm' : 'Important alert';

  useEffect(() => {
    if (!alert) return;
    buttonRef.current?.focus();
    if ('vibrate' in navigator) navigator.vibrate(400);
  }, [alert]);

  return (
    <>
      <div className="visually-hidden" role="alert" aria-live="assertive" aria-atomic="true">
        {alert ? `${title}. ${alert.message}` : ''}
      </div>
      {alert && (
        <div
          className="alert-overlay alert-v3"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="alert-title"
          aria-describedby="alert-message"
        >
          <div className="alert-inner">
            <span className="alert-icon" aria-hidden="true">
              <TriangleAlert size={52} strokeWidth={2.2} />
            </span>
            <h2 id="alert-title">{title}</h2>
            <p id="alert-message" className="alert-message">
              {alert.message}
            </p>
            <div className="alert-v3-action">
              <button ref={buttonRef} className="alert-button" onClick={dismissAlert}>
                I understand
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
