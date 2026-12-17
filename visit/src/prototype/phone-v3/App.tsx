// Phone v3 prototype: Format choice, Tour (with the "Now on tour" bar and "Coming up"),
// Explore, Ask guide and Settings behind a bottom tab bar. Dev-only (prototype-phone-v3.html),
// never part of the build. Query: ?v=1..4 (Standard, Calm, Dark, 200% text), &screen=,
// &fmt=, &sheet=stop|preview, &net=reconnecting. Keys: N sends the next cue, C toggles the
// connection strip.
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import {
  Captions,
  ChevronDown,
  ChevronRight,
  CircleQuestionMark,
  Coffee,
  Compass,
  FileText,
  Hand,
  Image,
  Landmark,
  LogOut,
  MapPin,
  MessageCircle,
  Mountain,
  Footprints,
  CalendarDays,
  Pause,
  PenLine,
  Play,
  RotateCcw,
  Send,
  Settings as SettingsIcon,
  ThumbsDown,
  ThumbsUp,
  Route,
  TriangleAlert,
  Volume2,
  type LucideIcon,
} from 'lucide-react';
import { PUBLISHED, SIGN_CLIP, STOPS, TOUR, TOUR_TYPES, type Format, type TourType } from './data';

// ---------------------------------------------------------------- formats

type FormatInfo = { id: Format; label: string; line: string; icon: LucideIcon };

const FORMAT_LIST: FormatInfo[] = [
  { id: 'sign', label: 'Sign language', line: 'Signing video with captions', icon: Hand },
  { id: 'audio', label: 'Audio', line: 'Spoken descriptions', icon: Volume2 },
  { id: 'picture', label: 'Picture guide', line: 'Calm pictures, step by step', icon: Image },
  { id: 'captions', label: 'Large captions', line: 'Big text of everything said', icon: Captions },
  { id: 'text', label: 'Text', line: 'Plain text for screen readers and braille', icon: FileText },
];
const formatInfo = (f: Format) => FORMAT_LIST.find((x) => x.id === f)!;

const TYPE_ICON: Record<TourType, LucideIcon> = {
  museum: Landmark,
  park: Mountain,
  city: Footprints,
  event: CalendarDays,
};

const CARDS = [
  { id: 'yes', label: 'Yes', icon: ThumbsUp },
  { id: 'no', label: 'No', icon: ThumbsDown },
  { id: 'repeat', label: 'Please repeat', icon: RotateCcw },
  { id: 'write-down', label: 'Please write it down', icon: PenLine },
  { id: 'need-break', label: 'I need a break', icon: Coffee },
  { id: 'toilet', label: 'Where is the toilet?', icon: MapPin },
  { id: 'question', label: 'I have a question', icon: CircleQuestionMark },
  { id: 'help', label: 'Help', icon: TriangleAlert },
];

// ---------------------------------------------------------------- harness

type Mode = { name: string; theme: 'light' | 'dark'; calm: boolean; scale: 1 | 2 };
const MODES: Mode[] = [
  { name: 'Standard', theme: 'light', calm: false, scale: 1 },
  { name: 'Calm', theme: 'light', calm: true, scale: 1 },
  { name: 'Dark', theme: 'dark', calm: false, scale: 1 },
  { name: '200% text', theme: 'light', calm: false, scale: 2 },
];

type Tab = 'tour' | 'explore' | 'ask' | 'settings';
type Screen = 'format' | Tab;

const params = new URLSearchParams(location.search);

export function Harness() {
  const [mode, setMode] = useState(() => Math.min(Math.max((Number(params.get('v')) || 1) - 1, 0), MODES.length - 1));
  const [mount, setMount] = useState(0);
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
      else if (e.key === 'r' || e.key === 'R') setMount((k) => k + 1);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  return (
    <>
      <PhoneApp key={`${mode}-${mount}`} />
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

// ---------------------------------------------------------------- the app

function calmOrReduced() {
  return (
    document.documentElement.dataset.calm === 'true' || window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

function PhoneApp() {
  const [screen, setScreen] = useState<Screen>(() => (params.get('screen') as Screen) || 'format');
  const [format, setFormat] = useState<Format>(() => (params.get('fmt') as Format) || 'audio');
  const [position, setPosition] = useState(2);
  const [playing, setPlaying] = useState(false);
  const [reconnecting, setReconnecting] = useState(params.get('net') === 'reconnecting');
  const [sheet, setSheet] = useState<{ position: number; preview: boolean } | null>(() => {
    const s = params.get('sheet');
    if (s === 'stop') return { position: 2, preview: false };
    if (s === 'preview') return { position: 3, preview: true };
    return null;
  });
  const [announcement, setAnnouncement] = useState('');
  const [cueKey, setCueKey] = useState(0);
  const openerRef = useRef<HTMLElement | null>(null);
  const calm = document.documentElement.dataset.calm === 'true';

  // The guide's Next: move, announce, one soft flash (a still border in calm mode).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) return;
      if (e.key === 'n' || e.key === 'N') {
        setPosition((p) => {
          const next = p >= STOPS.length ? 1 : p + 1;
          setAnnouncement(`Now at stop ${next}, ${STOPS[next - 1].title}`);
          setCueKey((k) => k + 1);
          return next;
        });
      }
      if (e.key === 'c' || e.key === 'C') setReconnecting((r) => !r);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  const openSheet = (p: number, preview: boolean) => {
    openerRef.current = document.activeElement as HTMLElement;
    setSheet({ position: p, preview });
  };
  const closeSheet = () => {
    setSheet(null);
    requestAnimationFrame(() => openerRef.current?.focus());
  };

  if (screen === 'format') {
    return (
      <FormatChoice
        current={params.get('screen') === 'format' && params.get('fmt') ? format : null}
        onPick={(f) => {
          setFormat(f);
          setScreen('tour');
        }}
      />
    );
  }

  const stop = STOPS[position - 1];
  return (
    <div className="p3-app" data-format={format}>
      <div className="visually-hidden" role="status" aria-live="polite">
        {announcement}
      </div>
      {cueKey > 0 && <CueFlash key={cueKey} calm={calm} />}

      <main className="p3-main" inert={sheet ? true : undefined}>
        {screen === 'tour' && <TourTab position={position} onPreview={(p) => openSheet(p, true)} onOpen={() => openSheet(position, false)} />}
        {screen === 'explore' && <ExploreTab />}
        {screen === 'ask' && <AskTab />}
        {screen === 'settings' && <SettingsTab format={format} onChangeFormat={() => setScreen('format')} />}
      </main>

      <div className="p3-dock" inert={sheet ? true : undefined}>
        {reconnecting && (
          <p className="p3-strip" role="status">
            <span className="p3-strip-dot" aria-hidden="true" />
            Reconnecting, you won't miss a stop
          </p>
        )}
        <NowBar
          stop={stop}
          total={STOPS.length}
          format={format}
          playing={playing}
          calm={calm}
          onTogglePlay={() => setPlaying((p) => !p)}
          onOpen={() => openSheet(position, false)}
        />
        <TabBar current={screen} onGo={setScreen} />
      </div>

      {sheet && (
        <StopSheet
          stop={STOPS[sheet.position - 1]}
          guidePosition={position}
          preview={sheet.preview}
          format={format}
          playing={playing}
          calm={calm}
          onTogglePlay={() => setPlaying((p) => !p)}
          onClose={closeSheet}
        />
      )}
    </div>
  );
}

function CueFlash({ calm }: { calm: boolean }) {
  const [on, setOn] = useState(true);
  useEffect(() => {
    const t = setTimeout(() => setOn(false), calm ? 2000 : 400);
    return () => clearTimeout(t);
  }, [calm]);
  if (!on) return null;
  return <div className={calmOrReduced() ? 'p3-cue-border' : 'p3-cue-flash'} aria-hidden="true" />;
}

// ---------------------------------------------------------------- 1. format choice

function FormatChoice({ current, onPick }: { current: Format | null; onPick: (f: Format) => void }) {
  const headingRef = useRef<HTMLHeadingElement>(null);
  useEffect(() => headingRef.current?.focus(), []);
  const [calmOn, setCalmOn] = useState(document.documentElement.dataset.calm === 'true');
  return (
    <main className="p3-format">
      <p className="p3-eyebrow">
        {TOUR.venue} · {TOUR.code}
      </p>
      <h1 ref={headingRef} tabIndex={-1}>
        How would you like to receive information?
      </h1>
      <p className="p3-lede">Pick one. You can change it any time in Settings.</p>
      <ul className="p3-tiles">
        {FORMAT_LIST.map((f) => {
          const Icon = f.icon;
          return (
            <li key={f.id} className={`p3-tile-item is-${f.id}`}>
              <button
                type="button"
                className={`p3-tile is-${f.id}`}
                aria-pressed={current === f.id}
                onClick={() => onPick(f.id)}
              >
                <span className="p3-tile-icon" aria-hidden="true">
                  <Icon size={28} strokeWidth={2} />
                </span>
                <span className="p3-tile-text">
                  <span className="p3-tile-label">{f.label}</span>
                  <span className="p3-tile-line">{f.line}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <label className="p3-switch-row">
        <span>
          <span className="p3-switch-title">Calm mode</span>
          <span className="p3-switch-hint">Softer colours, no movement, no sounds</span>
        </span>
        <input
          type="checkbox"
          role="switch"
          checked={calmOn}
          onChange={(e) => {
            setCalmOn(e.target.checked);
            document.documentElement.dataset.calm = String(e.target.checked);
          }}
        />
      </label>
    </main>
  );
}

// ---------------------------------------------------------------- 2/3. tour tab

function TabHeading({ children, eyebrow }: { children: ReactNode; eyebrow?: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => ref.current?.focus(), []);
  return (
    <header className="p3-head">
      {eyebrow && <p className="p3-eyebrow">{eyebrow}</p>}
      <h1 ref={ref} tabIndex={-1}>
        {children}
      </h1>
    </header>
  );
}

function TourTab({ position, onPreview, onOpen }: { position: number; onPreview: (p: number) => void; onOpen: () => void }) {
  const later = STOPS.filter((s) => s.position > position);
  return (
    <>
      <TabHeading eyebrow={TOUR.venue}>{TOUR.title}</TabHeading>
      <p className="p3-live">
        <span className="p3-live-dot" aria-hidden="true" /> Live with your guide
      </p>

      <section className="p3-section" aria-labelledby="up-h">
        <h2 id="up-h">Coming up</h2>
        {later.length ? (
          <ul className="p3-shelf">
            {later.map((s) => (
              <li key={s.position}>
                <button type="button" className="p3-up" onClick={() => onPreview(s.position)}>
                  <img src={s.picture} alt="" loading="lazy" />
                  <span className="p3-up-stop">Stop {s.position}</span>
                  <span className="p3-up-title">{s.title}</span>
                  <span className="visually-hidden">, preview</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="p3-muted">This is the last stop.</p>
        )}
      </section>

      <section className="p3-section" aria-labelledby="all-h">
        <h2 id="all-h">All stops</h2>
        <ol className="p3-list">
          {STOPS.map((s) => {
            const state = s.position < position ? 'Done' : s.position === position ? 'Now' : null;
            return (
              <li key={s.position}>
                <button
                  type="button"
                  className="p3-row"
                  aria-current={s.position === position ? 'step' : undefined}
                  onClick={() => (s.position === position ? onOpen() : onPreview(s.position))}
                >
                  <span className="p3-row-num" aria-hidden="true">
                    {s.position}
                  </span>
                  <span className="p3-row-title">
                    <span className="visually-hidden">Stop {s.position}: </span>
                    {s.title}
                  </span>
                  {state && <span className={`p3-chip is-${state.toLowerCase()}`}>{state}</span>}
                </button>
              </li>
            );
          })}
        </ol>
      </section>
    </>
  );
}

// ---------------------------------------------------------------- now on tour bar

function NowBar(props: {
  stop: (typeof STOPS)[number];
  total: number;
  format: Format;
  playing: boolean;
  calm: boolean;
  onTogglePlay: () => void;
  onOpen: () => void;
}) {
  const { stop, total, format, playing, calm } = props;
  const info = formatInfo(format);
  const Icon = info.icon;
  return (
    <section className="p3-now" aria-label="Now on tour">
      <button type="button" className="p3-now-open" onClick={props.onOpen}>
        {format === 'sign' ? (
          <span className="p3-now-thumb is-video" aria-hidden="true">
            <video src={SIGN_CLIP[stop.position]} muted playsInline loop autoPlay={!calm} preload="metadata" />
          </span>
        ) : (
          <span className={`p3-now-thumb is-${format}`} aria-hidden="true">
            <Icon size={22} strokeWidth={2.2} />
          </span>
        )}
        <span className="p3-now-text">
          <span className="p3-now-stop">
            Stop {stop.position} of {total}
          </span>
          <span className="p3-now-title">{stop.title}</span>
        </span>
        <span className="visually-hidden">, open the stop</span>
      </button>
      {format === 'audio' && (
        <button
          type="button"
          className="p3-now-play"
          onClick={props.onTogglePlay}
          aria-label={playing ? 'Pause' : 'Play'}
        >
          {playing ? <Pause size={22} strokeWidth={2.4} aria-hidden="true" /> : <Play size={22} strokeWidth={2.4} aria-hidden="true" />}
        </button>
      )}
      <span className="p3-now-progress" aria-hidden="true">
        <span style={{ width: `${(stop.position / total) * 100}%` }} />
      </span>
    </section>
  );
}

// ---------------------------------------------------------------- tab bar

const TABS: { id: Tab; label: string; icon: LucideIcon }[] = [
  { id: 'tour', label: 'Tour', icon: Route },
  { id: 'explore', label: 'Explore', icon: Compass },
  { id: 'ask', label: 'Ask guide', icon: MessageCircle },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

function TabBar({ current, onGo }: { current: Screen; onGo: (t: Tab) => void }) {
  return (
    <nav className="p3-tabs" aria-label="Main">
      <ul>
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <li key={t.id}>
              <button
                type="button"
                className="p3-tab"
                aria-current={current === t.id ? 'page' : undefined}
                onClick={() => onGo(t.id)}
              >
                <span className="p3-tab-icon" aria-hidden="true">
                  <Icon size={22} strokeWidth={current === t.id ? 2.4 : 2} />
                </span>
                <span className="p3-tab-label">{t.label}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

// ---------------------------------------------------------------- full stop sheet

function StopSheet(props: {
  stop: (typeof STOPS)[number];
  guidePosition: number;
  preview: boolean;
  format: Format;
  playing: boolean;
  calm: boolean;
  onTogglePlay: () => void;
  onClose: () => void;
}) {
  const { stop, format, preview, playing, calm } = props;
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [closing, setClosing] = useState(false);
  useEffect(() => headingRef.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });
  // Exit is faster than entry and leaves the way it came (down).
  const close = () => {
    if (calmOrReduced()) return props.onClose();
    setClosing(true);
    setTimeout(props.onClose, 200);
  };
  return (
    <div className="p3-sheet-wrap">
      <div className="p3-scrim" aria-hidden="true" onClick={close} />
      <section
        className={`p3-sheet${closing ? ' is-closing' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-h"
        data-format={format}
      >
        <div className="p3-sheet-top">
          <button type="button" className="p3-sheet-close" onClick={close}>
            <ChevronDown size={22} strokeWidth={2.4} aria-hidden="true" />
            Close
          </button>
          <span className="p3-sheet-format">{formatInfo(format).label}</span>
        </div>
        {preview && (
          <p className="p3-preview-note">
            Preview. Your guide is at stop {props.guidePosition}; you will stay with them.
          </p>
        )}
        <p className="p3-eyebrow">
          Stop {stop.position} of {STOPS.length}
        </p>
        <h2 id="sheet-h" ref={headingRef} tabIndex={-1} className="p3-sheet-title">
          {stop.title}
        </h2>

        {format === 'sign' && (
          <figure className="p3-video">
            <video src={SIGN_CLIP[stop.position]} controls playsInline muted autoPlay={!calm} preload="metadata" />
            <figcaption className="p3-caption-pill">{stop.text.split('. ')[0]}.</figcaption>
          </figure>
        )}
        {(format === 'audio' || format === 'picture') && (
          <img className="p3-sheet-pic" src={stop.picture} alt={stop.alt} />
        )}
        {format === 'audio' && (
          <div className="p3-audio-controls">
            <button type="button" className="p3-big-play" onClick={props.onTogglePlay}>
              {playing ? <Pause size={30} strokeWidth={2.4} aria-hidden="true" /> : <Play size={30} strokeWidth={2.4} aria-hidden="true" />}
              {playing ? 'Pause' : 'Play'}
            </button>
            <button type="button" className="p3-ghost">
              <RotateCcw size={20} strokeWidth={2.2} aria-hidden="true" />
              Replay
            </button>
          </div>
        )}
        <p className={format === 'captions' ? 'p3-sheet-text is-large' : 'p3-sheet-text'}>{stop.text}</p>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------- 5. explore

function ExploreTab() {
  return (
    <>
      <TabHeading>Explore</TabHeading>
      <p className="p3-lede">Tours you can join with VisitX.</p>
      {TOUR_TYPES.map((type) => {
        const tours = PUBLISHED.filter((t) => t.type === type.id);
        if (!tours.length) return null;
        const Icon = TYPE_ICON[type.id];
        return (
          <section key={type.id} className="p3-section" aria-labelledby={`t-${type.id}`}>
            <h2 id={`t-${type.id}`}>{type.label}</h2>
            <ul className="p3-tourlist">
              {tours.map((t) => (
                <li key={t.code}>
                  <a className="p3-tourcard" href={`/join/${t.code}`}>
                    <span className={`p3-cover is-${type.id}`} aria-hidden="true">
                      <Icon size={26} strokeWidth={1.8} />
                    </span>
                    <span className="p3-tourcard-text">
                      <span className="p3-tourcard-title">{t.title}</span>
                      <span className="p3-tourcard-venue">{t.venue}</span>
                      {t.code === TOUR.code ? (
                        <span className="p3-chip is-now">You're on this tour</span>
                      ) : (
                        <span className="p3-tourcard-code">Code {t.code}</span>
                      )}
                    </span>
                    <ChevronRight className="p3-tourcard-go" size={20} strokeWidth={2.2} aria-hidden="true" />
                  </a>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </>
  );
}

// ---------------------------------------------------------------- 4. ask guide

function AskTab() {
  const [text, setText] = useState('');
  const [sent, setSent] = useState('');
  const send = (label: string) => setSent(`Sent to your guide: ${label}`);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    send(text.trim());
    setText('');
  };
  return (
    <>
      <TabHeading>Ask your guide</TabHeading>
      <p className="p3-lede">Your guide sees it straight away.</p>
      <ul className="p3-cards">
        {CARDS.map((c) => {
          const Icon = c.icon;
          return (
            <li key={c.id}>
              <button type="button" className={`p3-card is-${c.id}`} onClick={() => send(c.label)}>
                <Icon size={26} strokeWidth={2} aria-hidden="true" />
                {c.label}
              </button>
            </li>
          );
        })}
      </ul>
      <form className="p3-type" onSubmit={submit}>
        <label htmlFor="msg">Type a message</label>
        <div className="p3-type-row">
          <input id="msg" value={text} maxLength={280} onChange={(e) => setText(e.target.value)} autoComplete="off" />
          <button type="submit" className="p3-send">
            <Send size={20} strokeWidth={2.2} aria-hidden="true" />
            Send
          </button>
        </div>
      </form>
      <p className="p3-sent" role="status">
        {sent}
      </p>
    </>
  );
}

// ---------------------------------------------------------------- settings

function SettingsTab({ format, onChangeFormat }: { format: Format; onChangeFormat: () => void }) {
  const root = document.documentElement;
  const [calmOn, setCalmOn] = useState(root.dataset.calm === 'true');
  const [scale, setScale] = useState(parseFloat(root.style.fontSize || '100') / 100);
  const [theme, setTheme] = useState(root.dataset.theme ?? 'light');
  const info = formatInfo(format);
  const Icon = info.icon;
  return (
    <>
      <TabHeading>Settings</TabHeading>
      <section className="p3-group" aria-labelledby="s-format">
        <h2 id="s-format">Format</h2>
        <div className="p3-setting">
          <span className={`p3-now-thumb is-${format}`} aria-hidden="true">
            <Icon size={20} strokeWidth={2.2} />
          </span>
          <span className="p3-setting-text">{info.label}</span>
          <button type="button" className="p3-ghost" onClick={onChangeFormat}>
            Change
          </button>
        </div>
      </section>
      <section className="p3-group" aria-labelledby="s-look">
        <h2 id="s-look">How it looks</h2>
        <label className="p3-switch-row">
          <span>
            <span className="p3-switch-title">Calm mode</span>
            <span className="p3-switch-hint">Softer colours, no movement, no sounds</span>
          </span>
          <input
            type="checkbox"
            role="switch"
            checked={calmOn}
            onChange={(e) => {
              setCalmOn(e.target.checked);
              root.dataset.calm = String(e.target.checked);
            }}
          />
        </label>
        <fieldset className="p3-seg">
          <legend>Text size</legend>
          {[1, 1.25, 1.5, 2].map((s) => (
            <label key={s}>
              <input
                type="radio"
                name="size"
                checked={scale === s}
                onChange={() => {
                  setScale(s);
                  root.style.fontSize = `${s * 100}%`;
                  root.dataset.largeText = String(s >= 1.5);
                }}
              />
              <span>{s * 100}%</span>
            </label>
          ))}
        </fieldset>
        <fieldset className="p3-seg">
          <legend>Appearance</legend>
          {(['light', 'dark'] as const).map((t) => (
            <label key={t}>
              <input
                type="radio"
                name="theme"
                checked={theme === t}
                onChange={() => {
                  setTheme(t);
                  root.dataset.theme = t;
                }}
              />
              <span>{t === 'light' ? 'Light' : 'Dark'}</span>
            </label>
          ))}
        </fieldset>
      </section>
      <button type="button" className="p3-leave">
        <LogOut size={20} strokeWidth={2.2} aria-hidden="true" />
        Leave the tour
      </button>
    </>
  );
}
