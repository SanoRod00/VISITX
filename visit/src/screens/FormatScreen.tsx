import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { FORMATS } from '../components/formats';
import { Screen } from '../components/Screen';
import { logEvent } from '../engine';
import { useSettings } from '../state/settings';
import type { Format } from '../types';

// V2, the most important screen. We ask about preference, never about disability.
export function FormatScreen() {
  const settings = useSettings();
  const navigate = useNavigate();
  const [choice, setChoice] = useState<Format | null>(settings.format);
  const [missing, setMissing] = useState(false);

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
    <Screen title="How would you like to receive information?" subtitle="You can change this at any time in Settings.">
      <form onSubmit={onSubmit} className="stack">
        <fieldset className="format-options" aria-describedby={missing ? 'format-missing' : undefined}>
          <legend className="visually-hidden">Choose a format</legend>
          {FORMATS.map((f) => (
            <label key={f.id} className={`format-option${choice === f.id ? ' is-selected' : ''}`}>
              <input
                type="radio"
                name="format"
                value={f.id}
                checked={choice === f.id}
                onChange={() => {
                  setChoice(f.id);
                  setMissing(false);
                }}
              />
              <span className="format-icon" aria-hidden="true">
                {f.icon}
              </span>
              <span className="format-text">
                <span className="format-label">{f.label}</span>
                <span className="format-description">{f.description}</span>
              </span>
              <span className="format-check" aria-hidden="true">
                {choice === f.id ? '✓' : ''}
              </span>
            </label>
          ))}
        </fieldset>

        <label className="switch-row">
          <input
            type="checkbox"
            role="switch"
            checked={settings.calm}
            onChange={(e) => settings.update({ calm: e.target.checked })}
          />
          <span>
            <span className="switch-label">Calm mode</span>
            <span className="switch-hint">No animation, no autoplay, softer colours</span>
          </span>
        </label>

        {missing && (
          <p id="format-missing" className="error" role="alert">
            Please choose one option.
          </p>
        )}
        <button className="button button-primary" type="submit">
          Continue
        </button>
      </form>
    </Screen>
  );
}
