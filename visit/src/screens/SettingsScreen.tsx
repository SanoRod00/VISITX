import { useEffect, useRef, type CSSProperties } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { FORMATS } from '../components/formats';
import { useSettings, type Appearance, type TextScale } from '../state/settings';
import { useTour } from '../state/tour';

const SIZES: { value: TextScale; label: string }[] = [
  { value: 1, label: 'Normal' },
  { value: 1.25, label: 'Large' },
  { value: 1.5, label: 'Larger' },
  { value: 2, label: 'Largest' },
];

const APPEARANCES: { value: Appearance; label: string }[] = [
  { value: 'auto', label: 'Auto' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
];

// V6, the Settings tab.
export function SettingsScreen() {
  const settings = useSettings();
  const tour = useTour();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const fmt = FORMATS.find((f) => f.id === settings.format);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = 'Settings · VisitX';
  }, []);

  // V9 is where a visit ends; the downloaded trip pack stays on the phone.
  const leaveTour = () => {
    tour.leave();
    navigate('/end');
  };

  const FormatIcon = fmt?.icon;

  return (
    <main className="tabpage">
      <header className="tabpage-head">
        <h1 ref={headingRef} tabIndex={-1}>
          Settings
        </h1>
      </header>

      <div className="settings-v3">
        <section aria-labelledby="format-heading">
          <h2 id="format-heading">Format</h2>
          <div className="settings-row">
            {fmt && FormatIcon && (
              <span className="settings-format-icon" style={{ background: fmt.color } as CSSProperties} aria-hidden="true">
                <FormatIcon size={20} strokeWidth={2.2} />
              </span>
            )}
            <span className="settings-row-text">{fmt ? fmt.label : 'Not chosen yet'}</span>
            <Link to="/format" className="pill-button is-quiet">
              Change<span className="visually-hidden"> format</span>
            </Link>
          </div>
        </section>

        <section aria-labelledby="look-heading">
          <h2 id="look-heading">How it looks</h2>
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

          <fieldset className="segmented">
            <legend>Text size</legend>
            {SIZES.map((s) => (
              <label key={s.value}>
                <input
                  type="radio"
                  name="text-size"
                  checked={settings.textScale === s.value}
                  onChange={() => settings.update({ textScale: s.value })}
                />
                <span>{s.label}</span>
              </label>
            ))}
          </fieldset>

          <fieldset className="segmented">
            <legend>Appearance</legend>
            {APPEARANCES.map((a) => (
              <label key={a.value}>
                <input
                  type="radio"
                  name="appearance"
                  checked={settings.appearance === a.value}
                  onChange={() => settings.update({ appearance: a.value })}
                />
                <span>{a.label}</span>
              </label>
            ))}
            <p className="segmented-hint">Auto follows your phone’s light or dark setting.</p>
          </fieldset>
        </section>

        <section aria-labelledby="alerts-heading">
          <h2 id="alerts-heading">Alerts</h2>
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
        </section>

        {tour.started ? (
          <button type="button" className="pill-button is-danger" onClick={leaveTour}>
            <LogOut aria-hidden="true" size={20} strokeWidth={2.2} />
            Leave the tour
          </button>
        ) : (
          <Link to="/" className="pill-button">
            Done
          </Link>
        )}
      </div>
    </main>
  );
}
