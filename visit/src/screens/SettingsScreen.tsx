import type { CSSProperties } from 'react';
import { useNavigate } from 'react-router-dom';
import { FORMATS } from '../components/formats';
import { Screen } from '../components/Screen';
import { logEvent } from '../engine';
import { useSettings, type TextScale } from '../state/settings';
import { useTour } from '../state/tour';
import type { Format } from '../types';

const SIZES: { value: TextScale; label: string }[] = [
  { value: 1, label: 'Normal' },
  { value: 1.25, label: 'Large' },
  { value: 1.5, label: 'Larger' },
  { value: 2, label: 'Largest' },
];

// V6
export function SettingsScreen() {
  const settings = useSettings();
  const { started } = useTour();
  const navigate = useNavigate();

  // Same as choosing on V2: Ready then saves the trip pack for the new format.
  const changeFormat = (format: Format) => {
    if (format === settings.format) return;
    settings.update({ format });
    logEvent('format', { format });
    navigate('/ready');
  };

  return (
    <Screen
      title="Settings"
      footer={
        <button className="button button-pill" onClick={() => navigate(started ? '/tour' : '/')}>
          Done
        </button>
      }
    >
      <div className="settings-list">
        <section className="settings-card" aria-labelledby="format-heading">
          <h2 id="format-heading">Format</h2>
          <div className="settings-formats" role="group" aria-labelledby="format-heading">
            {FORMATS.map((f) => {
              const Icon = f.icon;
              const selected = settings.format === f.id;
              return (
                <button
                  key={f.id}
                  className={`settings-format${selected ? ' is-selected' : ''}`}
                  style={{ '--fmt': f.color } as CSSProperties}
                  aria-pressed={selected}
                  onClick={() => changeFormat(f.id)}
                >
                  <Icon aria-hidden="true" size={18} strokeWidth={2} />
                  {f.label}
                </button>
              );
            })}
          </div>
        </section>

        <fieldset className="settings-card">
          <legend>Text size</legend>
          <div className="settings-sizes">
            {SIZES.map((s, i) => (
              <label
                key={s.value}
                className={`settings-size${settings.textScale === s.value ? ' is-selected' : ''}`}
                style={{ '--i': i } as CSSProperties}
              >
                <input
                  type="radio"
                  name="text-size"
                  checked={settings.textScale === s.value}
                  onChange={() => settings.update({ textScale: s.value })}
                />
                <span aria-hidden="true">A</span>
                <span className="visually-hidden">{s.label}</span>
              </label>
            ))}
          </div>
        </fieldset>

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

        <label className="switch-card is-card">
          <input
            type="checkbox"
            role="switch"
            checked={settings.soundAlerts}
            onChange={(e) => settings.update({ soundAlerts: e.target.checked })}
          />
          <span className="switch-text">
            <span className="switch-label">Sound alerts</span>
            <span className="switch-hint">Your screen flashes if the phone hears a fire alarm</span>
          </span>
          <span className="switch-track" aria-hidden="true">
            <span className="switch-thumb" />
          </span>
        </label>
      </div>
    </Screen>
  );
}
