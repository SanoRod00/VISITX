import { Mic } from 'lucide-react';
import { useTour } from '../../state/tour';

type Props = { variant: 'pill' | 'panel'; large?: boolean };

// pill: the latest line, over the sign video. panel: the last few lines, in the stop card.
export function LiveCaptions({ variant, large = false }: Props) {
  const { captions } = useTour();

  if (variant === 'pill') {
    const last = captions[captions.length - 1];
    return (
      <div className="live-pill">
        <span className="live-pill-mic" aria-hidden="true">
          <Mic size={15} strokeWidth={2.4} />
        </span>
        <span className="live-pill-label">Guide, live</span>
        <span className="live-pill-text" role="log" aria-live="polite">
          {last ? `“${last}”` : 'Captions appear here when the guide speaks.'}
        </span>
      </div>
    );
  }

  const recent = captions.slice(large ? -3 : -2);
  return (
    <section className={`live-panel${large ? ' is-large' : ''}`} aria-labelledby="live-captions-title">
      <h3 id="live-captions-title">What the guide is saying</h3>
      <div role="log" aria-live="polite">
        {recent.length === 0 ? (
          <p className="live-panel-empty">Captions appear here when the guide speaks.</p>
        ) : (
          recent.map((line, i) => <p key={`${captions.length}-${i}`}>{line}</p>)
        )}
      </div>
    </section>
  );
}
