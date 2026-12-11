import { useState, type CSSProperties, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, TriangleAlert } from 'lucide-react';
import { FORMATS } from '../components/formats';
import { Screen } from '../components/Screen';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';
import type { Format } from '../types';

// V2, the most important screen. We ask about preference, never about disability.
export function FormatScreen() {
  const settings = useSettings();
  const navigate = useNavigate();
  const { data } = useTour();
  const [choice, setChoice] = useState<Format | null>(settings.format);
  const [missing, setMissing] = useState(false);

  const chosen = FORMATS.find((f) => f.id === choice);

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
    <Screen
      eyebrow={data?.tour.title}
      title="How would you like to receive information?"
      subtitle="Choose one. You can change it any time."
      footer={
        <>
          {missing && (
            <p id="format-missing" className="error" role="alert">
              <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
              Please choose one option.
            </p>
          )}
          <button className="button button-primary button-large" type="submit" form="format-form">
            {chosen ? `Continue with ${chosen.label.toLowerCase()}` : 'Continue'}
          </button>
        </>
      }
    >
      <form id="format-form" onSubmit={onSubmit} className="format-form">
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
      </form>
    </Screen>
  );
}
