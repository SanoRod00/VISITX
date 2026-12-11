import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Check, TriangleAlert, X } from 'lucide-react';
import { ForestCutout } from '../components/ForestCutout';
import { FORMATS } from '../components/formats';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { Format } from '../types';

const TITLE = 'How would you like to receive information?';

// V2, the most important screen. We ask about preference, never about disability.
export function FormatScreen() {
  const settings = useSettings();
  const navigate = useNavigate();
  const { data } = useTour();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [choice, setChoice] = useState<Format | null>(settings.format);
  const [missing, setMissing] = useState(false);

  const chosen = FORMATS.find((f) => f.id === choice);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!choice) {
      setMissing(true);
      return;
    }
    settings.update({ format: choice });
    logEvent('format', { format: choice });
    navigate('/ready');
  };

  return (
    <div className="paper-page format-page">
      <div className="paper-window format-window">
        <div className="format-band">
          <ForestCutout variant="band" className="paper-art paper-art-phone" />
          <ForestCutout variant="side" className="paper-art paper-art-wide" />
        </div>

        <main className="format-main">
          <form onSubmit={onSubmit} className="format-form">
            <div className="format-head">
              <div className="brand">
                <span className="brand-mark" aria-hidden="true">
                  <X size={20} strokeWidth={2.6} />
                </span>
                <span className="brand-name">VisitX</span>
              </div>
              {data && <p className="format-eyebrow">{data.tour.title}</p>}
            </div>

            <div className="format-title">
              <h1 ref={headingRef} tabIndex={-1}>
                {TITLE}
              </h1>
              <p>Choose one. You can change it any time.</p>
            </div>

            <fieldset className="format-options" aria-describedby={missing ? 'format-missing' : undefined}>
              <legend className="visually-hidden">Choose a format</legend>
              {FORMATS.map((f) => {
                const Icon = f.icon;
                const selected = choice === f.id;
                return (
                  <label
                    key={f.id}
                    className={`format-option${selected ? ' is-selected' : ''}`}
                    style={{ '--fmt': f.color, '--fmt-tint': f.tint } as CSSProperties}
                  >
                    <input
                      type="radio"
                      name="format"
                      value={f.id}
                      checked={selected}
                      onChange={() => {
                        setChoice(f.id);
                        setMissing(false);
                      }}
                    />
                    <span className="format-icon" aria-hidden="true">
                      <Icon size={26} strokeWidth={2} />
                    </span>
                    <span className="format-text">
                      <span className="format-label">{f.label}</span>
                      <span className="format-description">{f.description}</span>
                    </span>
                    <span className="format-check" aria-hidden="true">
                      {selected && <Check size={16} strokeWidth={3} />}
                    </span>
                  </label>
                );
              })}
            </fieldset>

            <div className="format-actions">
              <label className="switch-card">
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

              <div className="format-submit">
                {missing && (
                  <p id="format-missing" className="error" role="alert">
                    <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
                    Please choose one option.
                  </p>
                )}
                <button
                  className="button button-pill"
                  type="submit"
                  style={chosen ? ({ '--pill': chosen.color } as CSSProperties) : undefined}
                >
                  {chosen ? `Continue with ${chosen.label.toLowerCase()}` : 'Continue'}
                  <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />
                </button>
              </div>
            </div>
          </form>
        </main>
      </div>
    </div>
  );
}
