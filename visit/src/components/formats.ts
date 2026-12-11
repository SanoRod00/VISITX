import type { Format } from '../types';

export const FORMATS: { id: Format; label: string; description: string; icon: string }[] = [
  { id: 'sign', label: 'Sign language', description: 'Signing video with captions', icon: '🤟' },
  { id: 'audio', label: 'Audio', description: 'Spoken descriptions', icon: '🔊' },
  { id: 'picture', label: 'Picture guide', description: 'Calm pictures, step by step', icon: '🖼️' },
  { id: 'captions', label: 'Large captions', description: 'Big text of everything said', icon: '💬' },
  { id: 'text', label: 'Text', description: 'Plain text, works with screen readers and braille', icon: '📄' },
];

export const formatLabel = (format: Format) => FORMATS.find((f) => f.id === format)?.label ?? format;
