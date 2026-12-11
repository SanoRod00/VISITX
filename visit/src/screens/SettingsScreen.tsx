import { useNavigate } from 'react-router-dom';
import { formatLabel } from '../components/formats';
import { Screen } from '../components/Screen';
import { useSettings, type TextScale } from '../state/settings';
import { useTour } from '../state/tour';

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

  return (
    <Screen
      title="Settings"
      footer={
        <button className="button button-primary" onClick={() => navigate(started ? '/tour' : '/')}>
          Done
        </button>
      }
    >
      <div className="stack">
        <section className="settings-group" aria-labelledby="format-heading">
          <h2 id="format-heading" className="section-label">
            How you receive information
          </h2>
          <p className="lead">{settings.format ? formatLabel(settings.format) : 'Not chosen yet'}</p>
          <button className="button button-secondary" onClick={() => navigate('/format')}>
            Change format
          </button>
        </section>

        <fieldset className="settings-group">
          <legend className="section-label">Text size</legend>
          <div className="size-options">
            {SIZES.map((s) => (
              <label key={s.value} className={`size-option${settings.textScale === s.value ? ' is-selected' : ''}`}>
                <input
                  type="radio"
                  name="text-size"
                  checked={settings.textScale === s.value}
                  onChange={() => settings.update({ textScale: s.value })}
                />
                <span>{s.label}</span>
              </label>
            ))}
          </div>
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

        <label className="switch-row">
          <input
            type="checkbox"
            role="switch"
            checked={settings.soundAlerts}
            onChange={(e) => settings.update({ soundAlerts: e.target.checked })}
          />
          <span>
            <span className="switch-label">Sound alerts</span>
            <span className="switch-hint">Your screen flashes red if the phone hears a fire alarm. Sound never leaves your phone.</span>
          </span>
        </label>
      </div>
    </Screen>
  );
}
