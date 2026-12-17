import { useEffect, useRef, type CSSProperties } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check } from 'lucide-react';
import { FORMATS } from '../components/formats';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { Format } from '../types';

const TITLE = 'How would you like to receive information?';

// V2, the most important screen. We ask about preference, never about disability.
// Phone v3: one big colour tile per format; a tap chooses it and goes on (the saved one is marked).
export function FormatScreen() {
  const settings = useSettings();
  const navigate = useNavigate();
  const { data } = useTour();
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  const choose = (format: Format) => {
    settings.update({ format });
    logEvent('format', { format });
    navigate('/ready');
  };

  return (
    <main className="format-v3">
      {data && (
        <p className="tabpage-eyebrow">
          {data.tour.venue} · {data.tour.title}
        </p>
      )}
      <h1 ref={headingRef} tabIndex={-1}>
        {TITLE}
      </h1>
      <p className="tabpage-lede">Pick one. You can change it any time in Settings.</p>

      <ul className="format-tiles">
        {FORMATS.map((f) => {
          const Icon = f.icon;
          const chosen = settings.format === f.id;
          return (
            <li key={f.id} className={`format-tile-item is-${f.id}`}>
              <button
                type="button"
                className="format-tile"
                aria-pressed={chosen}
                onClick={() => choose(f.id)}
                style={{ '--tile': f.color, '--tile-tint': f.tint, '--tile-light': f.light } as CSSProperties}
              >
                <span className="format-tile-icon" aria-hidden="true">
                  <Icon size={28} strokeWidth={2} />
                </span>
                <span className="format-tile-text">
                  <span className="format-tile-label">{f.label}</span>
                  <span className="format-tile-line">{f.description}</span>
                </span>
                {chosen && (
                  <span className="format-tile-check" aria-hidden="true">
                    <Check size={16} strokeWidth={3} />
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ul>

      <label className="switch-card is-card">
        <input
          type="checkbox"
          role="switch"
          checked={settings.calm}
          onChange={(e) => settings.update({ calm: e.target.checked })}
        />
        <span className="switch-text">
          <span className="switch-label">Calm mode</span>
          <span className="switch-hint">No motion, no autoplay, softer colours</span>
        </span>
        <span className="switch-track" aria-hidden="true">
          <span className="switch-thumb" />
        </span>
      </label>
    </main>
  );
}
