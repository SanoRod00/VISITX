import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Screen } from '../components/Screen';
import { logEvent, sendReply } from '../engine';
import { useTour } from '../state/tour';

// Emoji stand in for pictograms until we pick licensed ones (ARASAAC is CC BY-NC-SA).
const CARDS = [
  { id: 'yes', label: 'Yes', icon: '👍' },
  { id: 'no', label: 'No', icon: '👎' },
  { id: 'repeat', label: 'Please repeat', icon: '🔁' },
  { id: 'write-down', label: 'Please write it down', icon: '✍️' },
  { id: 'need-break', label: 'I need a break', icon: '🪑' },
  { id: 'toilet', label: 'Where is the toilet?', icon: '🚻' },
  { id: 'question', label: 'I have a question', icon: '❓' },
  { id: 'help', label: 'Help', icon: '🆘' },
];

// V5
export function ReplyScreen() {
  const { data, started } = useTour();
  const navigate = useNavigate();
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);

  if (!data || !started) return <Navigate to="/" replace />;
  const sessionId = data.sessionId ?? data.tour.id;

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
    <Screen
      title="Reply to your guide"
      subtitle="Tap a card, or type a message."
      footer={
        <button className="button button-secondary" onClick={() => navigate('/tour')}>
          Back to the tour
        </button>
      }
    >
      <div className="stack">
        <ul className="reply-grid" role="list">
          {CARDS.map((card) => (
            <li key={card.id}>
              <button className="reply-card" onClick={() => send({ cardId: card.id })} disabled={sending}>
                <span className="reply-icon" aria-hidden="true">
                  {card.icon}
                </span>
                <span>{card.label}</span>
              </button>
            </li>
          ))}
        </ul>

        <form onSubmit={onSubmit} className="stack">
          <label htmlFor="reply-text" className="field-label">
            Type a message
          </label>
          <textarea
            id="reply-text"
            className="input"
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button className="button button-primary" type="submit" disabled={sending || !text.trim()}>
            Send message
          </button>
        </form>
      </div>
    </Screen>
  );
}
