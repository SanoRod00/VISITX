import { Captions, FileText, Hand, Image, Volume2, type LucideIcon } from 'lucide-react';
import type { Format } from '../types';

// color, tint and light come from docs/design/README.md; each format keeps its colour on every screen.
// light is the calm tiles' edge and their text on dark.
export const FORMATS: {
  id: Format;
  label: string;
  description: string;
  icon: LucideIcon;
  color: string;
  tint: string;
  light: string;
}[] = [
  { id: 'sign', label: 'Sign language', description: 'Signing video with captions', icon: Hand, color: '#5B21B6', tint: '#EDE7FB', light: '#C4B5FD' },
  { id: 'audio', label: 'Audio', description: 'Spoken descriptions', icon: Volume2, color: '#1D4ED8', tint: '#E6EEFD', light: '#93B4FA' },
  { id: 'picture', label: 'Picture guide', description: 'Calm pictures, step by step', icon: Image, color: '#1F6B43', tint: '#E4F2EA', light: '#8FD3A8' },
  { id: 'captions', label: 'Large captions', description: 'Big text of everything said', icon: Captions, color: '#9A4A06', tint: '#FBEEDC', light: '#F2A541' },
  { id: 'text', label: 'Text', description: 'Plain text for screen readers and braille', icon: FileText, color: '#334155', tint: '#EAEDF1', light: '#CBD5E1' },
];

export const formatLabel = (format: Format) => FORMATS.find((f) => f.id === format)?.label ?? format;
