import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

type Props = {
  label: string;
  onClose: () => void;
  className?: string;
  children: (close: () => void) => ReactNode;
};

const still = () =>
  document.documentElement.dataset.calm === 'true' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// A sheet over the tabs: rises from the bottom (the bar it opened from), leaves the same way,
// faster. Escape and the scrim close it. It sits outside the tabs (a portal), so the tabs can be
// inert while it is open.
export function Sheet({ label, onClose, className, children }: Props) {
  const [closing, setClosing] = useState(false);
  const closeRef = useRef<() => void>(() => {});

  const close = () => {
    if (closing) return;
    if (still()) return onClose();
    setClosing(true);
    setTimeout(onClose, 200);
  };
  closeRef.current = close;

  useEffect(() => {
    const page = document.querySelector('.tabs-app');
    page?.setAttribute('inert', '');
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && closeRef.current();
    document.addEventListener('keydown', onKey);
    return () => {
      page?.removeAttribute('inert');
      document.removeEventListener('keydown', onKey);
    };
  }, []);

  return createPortal(
    <div className={`sheet-layer${closing ? ' is-closing' : ''}`}>
      <div className="sheet-scrim" aria-hidden="true" onClick={close} />
      <div className={`sheet ${className ?? ''}`} role="dialog" aria-modal="true" aria-label={label}>
        {children(close)}
      </div>
    </div>,
    document.body,
  );
}
