import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { Navigate } from 'react-router-dom';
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

const TITLE = 'Ask your guide';

// V5, the Ask guide tab: reply cards and a typed message.
export function ReplyScreen() {
  const { data, started } = useTour();
  const { format } = useSettings();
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
    <main className="tabpage reply-tab" data-format={format ?? undefined} style={{ '--fmt': fmt.color } as CSSProperties}>
      <header className="tabpage-head">
        <h1 ref={headingRef} tabIndex={-1}>
          {TITLE}
        </h1>
        <p className="tabpage-lede">Tap a card, or type a message. Your guide sees it straight away.</p>
      </header>

      <ul className="reply-cards" role="list">
        {CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <li key={card.id}>
              <button
                className={`reply-card-v3 is-${card.id}`}
                onClick={() => send({ cardId: card.id })}
                disabled={sending}
              >
                <Icon aria-hidden="true" size={26} strokeWidth={2} />
                <span>{card.label}</span>
              </button>
            </li>
          );
        })}
      </ul>

      <form onSubmit={onSubmit} className="reply-type">
        <label htmlFor="reply-text">Type a message</label>
        <div className="reply-type-row">
          <input
            id="reply-text"
            value={text}
            maxLength={280}
            onChange={(e) => setText(e.target.value)}
            placeholder="How long is the walk?"
            autoComplete="off"
          />
          <button className="pill-button" type="submit" disabled={sending || !text.trim()}>
            <Send aria-hidden="true" size={20} strokeWidth={2.2} />
            Send
          </button>
        </div>
      </form>
    </main>
  );
}
