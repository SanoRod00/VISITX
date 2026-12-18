import { useEffect, useRef } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { Armchair, ChevronLeft } from 'lucide-react';
import { useTour } from '../state/tour';
import type { Level } from '../types';

const WORDS: Record<'loud' | 'bright' | 'busy', Record<Level, string>> = {
  loud: { 1: 'Quiet', 2: 'Some noise', 3: 'Loud' },
  bright: { 1: 'Soft light', 2: 'Some bright light', 3: 'Very bright' },
  busy: { 1: 'Few people', 2: 'Some people', 3: 'Many people' },
};

// Word first, meter second, so the meaning never depends on colour or shape alone. [Sano] On
// screen the meters line up in one column, so the three levels compare at a glance.
function Scale({ kind, level }: { kind: 'loud' | 'bright' | 'busy'; level: Level }) {
  const names = { loud: 'Noise', bright: 'Light', busy: 'People' };
  return (
    <div className="scale-v3">
      <dt>{names[kind]}</dt>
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

const TITLE = 'Know before you go';

// V7. [Sano] Phone v3b: a page with Back, one card per area.
export function KnowBeforeScreen() {
  const { data } = useTour();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  if (!data) return <Navigate to="/" replace />;
  const info = data.visitInfo;
  const back = () => navigate(-1);

  return (
    <main className="v3-page before-v3">
      <div className="v3-top">
        <button type="button" className="tour-close" onClick={back}>
          <ChevronLeft aria-hidden="true" size={20} strokeWidth={2.4} />
          Back
        </button>
      </div>
      <div className="v3-body">
        <h1 ref={headingRef} tabIndex={-1}>
          {TITLE}
        </h1>
        <p className="tabpage-lede">The whole visit, step by step.</p>

        {!info ? (
          <p>This venue hasn’t added this information yet.</p>
        ) : (
          <>
            <ol className="area-v3-list">
              {info.areas.map((area, i) => (
                <li key={area.name} className="area-v3">
                  {/* An area without a photo shows none, not an empty frame. */}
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
                <p>{info.quietSpace}</p>
              </div>
            </section>
          </>
        )}

        <button type="button" className="pill-button is-quiet v3-wide" onClick={back}>
          Back
        </button>
      </div>
    </main>
  );
}
