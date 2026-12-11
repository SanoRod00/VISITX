import { useTour } from '../../state/tour';

export function LiveCaptions({ large = false }: { large?: boolean }) {
  const { captions } = useTour();
  const recent = captions.slice(large ? -3 : -2);

  return (
    <section className={`live-captions${large ? ' is-large' : ''}`} aria-labelledby="live-captions-title">
      <h3 id="live-captions-title" className="section-label">
        What the guide is saying
      </h3>
      <div role="log" aria-live="polite">
        {recent.length === 0 ? (
          <p className="muted">Captions appear here when the guide speaks.</p>
        ) : (
          recent.map((line, i) => <p key={`${captions.length}-${i}`}>{line}</p>)
        )}
      </div>
    </section>
  );
}
