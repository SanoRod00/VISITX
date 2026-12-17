// Phone v3b prototype: Join, Ready, Know before you go, Alert and End in the phone v3 look, so the
// whole visitor app is one product. Dev-only (prototype-phone-v3b.html), never part of the build.
// Query: ?v=1..4 (Standard, Calm, Dark, 200% text), &screen=join|ready|before|end,
// &state=error|loading|failed|rated, &alert=1. Keys: 1-4 switch mode, A shows the alert.
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react';
import {
  ArrowRight,
  Armchair,
  Check,
  ChevronLeft,
  ChevronRight,
  Compass,
  Download,
  Frown,
  House,
  Image,
  Meh,
  RotateCcw,
  Smile,
  TriangleAlert,
  X,
} from 'lucide-react';
import { ForestCutout } from '../../components/ForestCutout';
import { FORMATS } from '../../components/formats';
import { ALERT, AREAS, QUIET_SPACE, TOUR, type Level } from './data';

// ---------------------------------------------------------------- harness

type Mode = { name: string; theme: 'light' | 'dark'; calm: boolean; scale: 1 | 2 };
const MODES: Mode[] = [
  { name: 'Standard', theme: 'light', calm: false, scale: 1 },
  { name: 'Calm', theme: 'light', calm: true, scale: 1 },
  { name: 'Dark', theme: 'dark', calm: false, scale: 1 },
  { name: '200% text', theme: 'light', calm: false, scale: 2 },
];

type Screen = 'join' | 'ready' | 'before' | 'end';
const params = new URLSearchParams(location.search);

export function Harness() {
  const [mode, setMode] = useState(() => Math.min(Math.max((Number(params.get('v')) || 1) - 1, 0), MODES.length - 1));
  const pickerRef = useRef<HTMLElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const highlightRef = useRef<HTMLSpanElement>(null);
  const m = MODES[mode];

  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = m.theme;
    root.dataset.calm = String(m.calm);
    root.dataset.largeText = String(m.scale >= 1.5);
    root.style.fontSize = `${m.scale * 100}%`;
    const url = new URL(location.href);
    url.searchParams.set('v', String(mode + 1));
    history.replaceState(null, '', url);
    const el = itemRefs.current[mode];
    if (el && highlightRef.current) {
      highlightRef.current.style.width = `${el.offsetWidth}px`;
      highlightRef.current.style.transform = `translateX(${el.offsetLeft}px)`;
    }
  }, [mode, m]);

  useEffect(() => {
    requestAnimationFrame(() => requestAnimationFrame(() => pickerRef.current?.setAttribute('data-ready', '')));
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const n = parseInt(e.key, 10);
      if (n >= 1 && n <= MODES.length) setMode(n - 1);
      else if (e.key === 'ArrowRight') setMode((i) => (i + 1) % MODES.length);
      else if (e.key === 'ArrowLeft') setMode((i) => (i - 1 + MODES.length) % MODES.length);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  return (
    <>
      <PhoneApp key={mode} />
      {params.get('picker') !== '0' && (
        <nav className="proto-picker" data-position="top" aria-label="Prototype variants" ref={pickerRef}>
          <span className="proto-picker-highlight" aria-hidden="true" ref={highlightRef} />
          {MODES.map((x, i) => (
            <button
              key={x.name}
              ref={(el) => {
                itemRefs.current[i] = el;
              }}
              className="proto-picker-item"
              data-active={i === mode ? '' : undefined}
              aria-current={i === mode ? 'true' : undefined}
              onClick={() => setMode(i)}
            >
              {x.name}
            </button>
          ))}
        </nav>
      )}
    </>
  );
}

// ---------------------------------------------------------------- the screens

function PhoneApp() {
  const [screen, setScreen] = useState<Screen>(() => (params.get('screen') as Screen) || 'join');
  const [alert, setAlert] = useState(params.get('alert') === '1');

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (/^(INPUT|TEXTAREA)$/.test(t.tagName)) return;
      if (e.key === 'a' || e.key === 'A') setAlert(true);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    window.scrollTo(0, 0);
    document.querySelector<HTMLElement>('main h1')?.focus();
  }, [screen]);

  return (
    <>
      <div inert={alert ? true : undefined}>
        {screen === 'join' && <Join onJoin={() => setScreen('ready')} />}
        {screen === 'ready' && <Ready onBefore={() => setScreen('before')} onStart={() => setScreen('end')} />}
        {screen === 'before' && <Before onBack={() => setScreen('ready')} />}
        {screen === 'end' && <End onHome={() => setScreen('join')} />}
      </div>
      {alert && <Alert onDismiss={() => setAlert(false)} />}
    </>
  );
}

function Brand() {
  return (
    <div className="brand v3-brand">
      <span className="brand-mark" aria-hidden="true">
        <X size={20} strokeWidth={2.6} />
      </span>
      <span className="brand-name">VisitX</span>
    </div>
  );
}

// ------------------------------------------------ Join

function Join({ onJoin }: { onJoin: () => void }) {
  const [code, setCode] = useState('');
  const [error, setError] = useState(
    params.get('state') === 'error' ? "We couldn't find that tour. Check the code." : '',
  );

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!code.trim()) return setError('Please type the code your guide gave you.');
    if (code.trim().toUpperCase() !== TOUR.code) return setError("We couldn't find that tour. Check the code.");
    onJoin();
  };

  return (
    <main className="v3-page join-v3">
      <div className="v3-cover">
        <ForestCutout variant="ready" className="v3-cover-art" />
        <Brand />
      </div>

      <div className="v3-body">
        <h1 tabIndex={-1}>Every visitor, every sense.</h1>
        <p className="tabpage-lede">
          Follow your guide in sign language, audio, pictures, large captions or plain text. No app to install.
        </p>

        <ul className="join-v3-formats" aria-label="Ways to follow the tour">
          {FORMATS.map((f) => {
            const Icon = f.icon;
            return (
              <li key={f.id} className={`is-${f.id}`}>
                <span className="join-v3-format-icon" aria-hidden="true">
                  <Icon size={20} strokeWidth={2} />
                </span>
                {f.id === 'captions' ? 'Captions' : f.id === 'picture' ? 'Pictures' : f.id === 'sign' ? 'Sign' : f.label}
              </li>
            );
          })}
        </ul>

        {/* The code box: same label, size, keyboard and wording as today. */}
        <form onSubmit={onSubmit} className="join-form join-v3-form" noValidate>
          <div className="join-field">
            <label htmlFor="join-code" className="join-label">
              Tour code
            </label>
            <input
              id="join-code"
              className="join-input"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              autoComplete="off"
              autoCapitalize="characters"
              spellCheck={false}
              placeholder="e.g. GOR1"
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? 'join-error' : undefined}
            />
          </div>
          {error && (
            <p id="join-error" className="error" role="alert">
              <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
              {error}
            </p>
          )}
          <button className="pill-button v3-wide" type="submit">
            Join tour
            <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />
          </button>
          <p className="join-hint">Or scan the QR code your guide shows you</p>
        </form>

        <a className="linkrow v3-card-link" href="#explore">
          <span className="v3-link-icon" aria-hidden="true">
            <Compass size={22} strokeWidth={2} />
          </span>
          <span className="v3-link-text">
            <span className="v3-link-title">Browse tours you can join</span>
            <span className="v3-link-hint">Museums, parks, city walks and events</span>
          </span>
          <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
        </a>
      </div>
    </main>
  );
}

// ------------------------------------------------ Ready

const toSize = (bytes: number) =>
  bytes >= 100_000 ? `${(bytes / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1000))} kB`;

function Ready({ onBefore, onStart }: { onBefore: () => void; onStart: () => void }) {
  const initial = params.get('state');
  const [loaded, setLoaded] = useState(initial === 'loading' || initial === 'failed' ? TOUR.packBytes * 0.42 : 0);
  const [failed, setFailed] = useState(initial === 'failed');
  const done = loaded >= TOUR.packBytes;
  const fmt = FORMATS.find((f) => f.id === 'audio')!;
  const Icon = fmt.icon;

  useEffect(() => {
    if (failed || done || initial === 'loading') return;
    const t = setTimeout(() => setLoaded((l) => Math.min(TOUR.packBytes, l + TOUR.packBytes / 6)), 220);
    return () => clearTimeout(t);
  }, [loaded, failed, done, initial]);

  const title = done ? 'You’re ready' : 'Getting your tour ready';

  return (
    <main className="v3-page ready-v3">
      <div className="v3-body">
        <p className="tabpage-eyebrow">
          {TOUR.venue} · {TOUR.title}
        </p>
        <h1 tabIndex={-1}>{title}</h1>
        <p className="tabpage-lede">
          {done
            ? 'Ready. This tour now works without internet.'
            : failed
              ? 'Nothing is lost: what is saved stays saved.'
              : `Downloading your tour, ${toSize(TOUR.packBytes)}`}
        </p>

        <section className="pack-card" aria-label="Your tour on this phone">
          <div className="pack-card-row">
            <span className={`pack-card-icon is-${fmt.id}`} aria-hidden="true">
              <Icon size={24} strokeWidth={2} />
            </span>
            <span className="pack-card-text">
              <span className="pack-card-title">{fmt.label}</span>
              <span className="pack-card-line">{TOUR.stops} stops</span>
            </span>
            <span className="pack-card-state" aria-hidden="true">
              {done ? <Check size={22} strokeWidth={2.8} /> : <Download size={20} strokeWidth={2.4} />}
            </span>
          </div>
          <div
            className="pack-card-progress"
            role="progressbar"
            aria-label="Download progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round((loaded / TOUR.packBytes) * 100)}
          >
            <span style={{ width: `${(loaded / TOUR.packBytes) * 100}%` }} />
          </div>
          <p className="pack-card-foot">
            {done ? `Saved for offline · ${toSize(TOUR.packBytes)}` : `${Math.round((loaded / TOUR.packBytes) * 100)}%`}
          </p>
        </section>

        {failed && (
          <div className="tabpage-problem">
            <p className="error" role="alert">
              <TriangleAlert aria-hidden="true" size={20} strokeWidth={2.4} />
              The download stopped. Check your connection.
            </p>
            <button type="button" className="pill-button is-quiet" onClick={() => setFailed(false)}>
              <RotateCcw aria-hidden="true" size={18} strokeWidth={2.2} />
              Try again
            </button>
          </div>
        )}

        <button type="button" className="linkrow v3-card-link" onClick={onBefore}>
          <span className="v3-link-icon" aria-hidden="true">
            <Image size={22} strokeWidth={2} />
          </span>
          <span className="v3-link-text">
            <span className="v3-link-title">See what to expect</span>
            <span className="v3-link-hint">Photos, noise and crowd levels, quiet space</span>
          </span>
          <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
        </button>
      </div>

      <div className="v3-footer">
        <button type="button" className="pill-button v3-wide" disabled={!done} onClick={onStart}>
          Start the tour
          <ArrowRight aria-hidden="true" size={20} strokeWidth={2.4} />
        </button>
      </div>
    </main>
  );
}

// ------------------------------------------------ Know before you go

const WORDS: Record<'loud' | 'bright' | 'busy', Record<Level, string>> = {
  loud: { 1: 'Quiet', 2: 'Some noise', 3: 'Loud' },
  bright: { 1: 'Soft light', 2: 'Some bright light', 3: 'Very bright' },
  busy: { 1: 'Few people', 2: 'Some people', 3: 'Many people' },
};
const NAMES = { loud: 'Noise', bright: 'Light', busy: 'People' };

function Scale({ kind, level }: { kind: 'loud' | 'bright' | 'busy'; level: Level }) {
  return (
    <div className="scale-v3">
      <dt>{NAMES[kind]}</dt>
      <dd>
        <span>{WORDS[kind][level]}</span>
        <span className={`scale-v3-meter is-${level}`} aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
      </dd>
    </div>
  );
}

function Before({ onBack }: { onBack: () => void }) {
  return (
    <main className="v3-page before-v3">
      <div className="v3-top">
        <button type="button" className="tour-close" onClick={onBack}>
          <ChevronLeft aria-hidden="true" size={20} strokeWidth={2.4} />
          Back
        </button>
      </div>
      <div className="v3-body">
        <h1 tabIndex={-1}>Know before you go</h1>
        <p className="tabpage-lede">The whole visit, step by step.</p>

        <ol className="area-v3-list">
          {AREAS.map((area, i) => (
            <li key={area.name} className="area-v3">
              {area.photo && <img src={area.photo} alt="" className="area-v3-photo" />}
              <h2 className="area-v3-title">
                <span className="area-v3-step" aria-hidden="true">
                  {i + 1}
                </span>
                {area.name}
              </h2>
              <p>{area.description}</p>
              <dl className="scales-v3">
                <Scale kind="loud" level={area.loud} />
                <Scale kind="bright" level={area.bright} />
                <Scale kind="busy" level={area.busy} />
              </dl>
            </li>
          ))}
        </ol>

        <section className="quiet-v3" aria-labelledby="quiet-heading">
          <span className="quiet-v3-icon" aria-hidden="true">
            <Armchair size={24} strokeWidth={2} />
          </span>
          <div>
            <h2 id="quiet-heading">Quiet space</h2>
            <p>{QUIET_SPACE}</p>
          </div>
        </section>

        <button type="button" className="pill-button is-quiet v3-wide" onClick={onBack}>
          Back
        </button>
      </div>
    </main>
  );
}

// ------------------------------------------------ Alert

function Alert({ onDismiss }: { onDismiss: () => void }) {
  const buttonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => buttonRef.current?.focus(), []);
  return (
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
        <h2 id="alert-title">{ALERT.title}</h2>
        <p id="alert-message" className="alert-message">
          {ALERT.message}
        </p>
        <div className="alert-v3-action">
          <button ref={buttonRef} className="alert-button" onClick={onDismiss}>
            I understand
          </button>
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------ End

const RATINGS = [
  { id: 'good', label: 'Good', icon: Smile },
  { id: 'okay', label: 'Okay', icon: Meh },
  { id: 'not-good', label: 'Not good', icon: Frown },
];

function End({ onHome }: { onHome: () => void }) {
  const [rated, setRated] = useState(params.get('state') === 'rated');
  const fmt = FORMATS.find((f) => f.id === 'audio')!;
  const Icon = fmt.icon;
  return (
    <main className="v3-page end-v3">
      <div className="v3-cover is-short">
        <ForestCutout variant="ready" className="v3-cover-art" />
        <Brand />
      </div>
      <div className="v3-body">
        <span className="end-v3-badge" aria-hidden="true">
          <Check size={34} strokeWidth={2.8} />
        </span>
        <h1 tabIndex={-1}>Thank you for visiting.</h1>

        <div className="end-v3-summary">
          <span className={`pack-card-icon is-${fmt.id}`} aria-hidden="true">
            <Icon size={22} strokeWidth={2} />
          </span>
          <span className="pack-card-text">
            <span className="end-v3-summary-title">{TOUR.title}</span>
            <span className="end-v3-summary-line">
              {TOUR.venue} · {TOUR.stops} stops
            </span>
          </span>
        </div>

        {rated ? (
          <p className="end-v3-thanks" role="status">
            Thank you. Your answer helps the venue.
          </p>
        ) : (
          <fieldset className="end-v3-rating">
            <legend>How was your visit? This is optional.</legend>
            <div className="end-v3-rating-row">
              {RATINGS.map((r) => {
                const RIcon = r.icon;
                return (
                  <button key={r.id} type="button" className={`end-v3-rate is-${r.id}`} onClick={() => setRated(true)}>
                    <RIcon aria-hidden="true" size={30} strokeWidth={2} />
                    {r.label}
                  </button>
                );
              })}
            </div>
          </fieldset>
        )}

        <button type="button" className="pill-button v3-wide" onClick={onHome}>
          <House aria-hidden="true" size={20} strokeWidth={2.4} />
          Back to home
        </button>
        <a className="linkrow v3-card-link" href="#explore">
          <span className="v3-link-icon" aria-hidden="true">
            <Compass size={22} strokeWidth={2} />
          </span>
          <span className="v3-link-text">
            <span className="v3-link-title">Find another tour</span>
            <span className="v3-link-hint">Explore tours you can join</span>
          </span>
          <ChevronRight aria-hidden="true" size={20} strokeWidth={2.2} />
        </a>
      </div>
    </main>
  );
}
