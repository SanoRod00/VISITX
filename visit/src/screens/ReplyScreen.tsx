import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import {
  CircleQuestionMark,
  Coffee,
  MapPin,
  PenLine,
  RotateCcw,
  Send,
  ThumbsDown,
  ThumbsUp,
  TriangleAlert,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import { FORMATS } from '../components/formats';
import { logEvent, sendReply } from '../engine';
import { useSettings } from '../state/settings';
import { useTour } from '../state/tour';

// Lucide icons stand in for pictograms until we pick licensed ones (ARASAAC is CC BY-NC-SA).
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

const TITLE = 'Reply to your guide';

// V5: a sheet over the dark tour.
export function ReplyScreen() {
  const { data, started } = useTour();
  const { format } = useSettings();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);

  useEffect(() => {
    // Same as Screen: focus the h1 so screen readers start at the top.
    headingRef.current?.focus();
    document.title = `${TITLE} · VisitX`;
  }, []);

  if (!data || !started) return <Navigate to="/" replace />;
  const sessionId = data.sessionId ?? data.tour.id;
  const fmt = FORMATS.find((f) => f.id === format) ?? FORMATS[0];

  const send = async (reply: { cardId: string } | { text: string }) => {
    setSending(true);
    try {
      await sendReply(sessionId, reply);
      logEvent('reply', 'cardId' in reply ? { cardId: reply.cardId } : { typed: true });
      toast.success('Sent to your guide');
      setText('');
    } catch {
      toast.error('Not sent. Please try again.');
    } finally {
      setSending(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim()) send({ text: text.trim() });
  };

  return (
    <div className="reply-page" data-format={format ?? undefined} style={{ '--fmt': fmt.color } as CSSProperties}>
      <div className="reply-behind" aria-hidden="true" />
      <main className="reply-sheet">
        <span className="reply-handle" aria-hidden="true" />
        <div className="reply-head">
          <div className="reply-title">
            <h1 ref={headingRef} tabIndex={-1}>
              {TITLE}
            </h1>
            <p>Tap a card, or type a message</p>
          </div>
          <button className="reply-close" onClick={() => navigate('/tour')} aria-label="Back to the tour">
            <X aria-hidden="true" size={20} strokeWidth={2.2} />
          </button>
        </div>

        <ul className="reply-grid" role="list">
          {CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <li key={card.id}>
                <button className="reply-card" onClick={() => send({ cardId: card.id })} disabled={sending}>
                  <Icon
                    aria-hidden="true"
                    size={24}
                    strokeWidth={2}
                    className={card.id === 'help' ? 'reply-icon-help' : undefined}
                  />
                  <span>{card.label}</span>
                </button>
              </li>
            );
          })}
        </ul>

        <form onSubmit={onSubmit} className="reply-form">
          <label htmlFor="reply-text" className="reply-label">
            Or type a message
          </label>
          <div className="reply-row">
            <input
              id="reply-text"
              className="reply-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="How long is the walk?"
              autoComplete="off"
            />
            <button className="reply-send" type="submit" disabled={sending || !text.trim()} aria-label="Send message">
              <Send aria-hidden="true" size={20} strokeWidth={2.2} />
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
