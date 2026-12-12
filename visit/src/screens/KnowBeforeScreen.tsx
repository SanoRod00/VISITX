import { Navigate, useNavigate } from 'react-router-dom';
import { Screen } from '../components/Screen';
import { useTour } from '../state/tour';
import type { Level } from '../types';

const WORDS: Record<'loud' | 'bright' | 'busy', Record<Level, string>> = {
  loud: { 1: 'Quiet', 2: 'Some noise', 3: 'Loud' },
  bright: { 1: 'Soft light', 2: 'Some bright light', 3: 'Very bright' },
  busy: { 1: 'Few people', 2: 'Some people', 3: 'Many people' },
};

// Word first, dots second, so the meaning never depends on colour or shape alone.
function Scale({ kind, level }: { kind: 'loud' | 'bright' | 'busy'; level: Level }) {
  const names = { loud: 'Noise', bright: 'Light', busy: 'People' };
  return (
    <div className="scale">
      <dt>{names[kind]}</dt>
      <dd>
        <span>{WORDS[kind][level]}</span>
        <span className="scale-dots" aria-hidden="true">
          {[1, 2, 3].map((n) => (
            <span key={n} className={n <= level ? 'dot is-on' : 'dot'} />
          ))}
        </span>
      </dd>
    </div>
  );
}

// V7
export function KnowBeforeScreen() {
  const { data } = useTour();
  const navigate = useNavigate();
  if (!data) return <Navigate to="/" replace />;
  const info = data.visitInfo;

  return (
    <Screen
      title="Know before you go"
      subtitle="The whole visit, step by step."
      footer={
        <button className="button button-pill button-pill-light" onClick={() => navigate(-1)}>
          Back
        </button>
      }
    >
      {!info ? (
        <p className="lead">This venue hasn’t added this information yet.</p>
      ) : (
        <div className="area-stack">
          <ol className="area-list">
            {info.areas.map((area, i) => (
              <li key={area.name} className="area-card">
                {/* The plan asks for photo steps, so the photo stays even though the artboard leaves it out. */}
                <img src={area.photo} alt="" className="area-photo" />
                <h2 className="area-title">
                  <span className="step-number" aria-hidden="true">
                    {i + 1}
                  </span>
                  {area.name}
                </h2>
                <p>{area.description}</p>
                <dl className="scales">
                  <Scale kind="loud" level={area.loud} />
                  <Scale kind="bright" level={area.bright} />
                  <Scale kind="busy" level={area.busy} />
                </dl>
              </li>
            ))}
          </ol>
          <section className="quiet-space" aria-labelledby="quiet-heading">
            <h2 id="quiet-heading">Quiet space</h2>
            <p>{info.quietSpace}</p>
          </section>
        </div>
      )}
    </Screen>
  );
}
