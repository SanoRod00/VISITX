import { Captions, FileText, Image, Pointer, Volume2, type LucideIcon } from 'lucide-react';
import type { Format } from '../types';

// color and tint come from docs/design/README.md; each format keeps its colour on every screen.
export const FORMATS: { id: Format; label: string; description: string; icon: LucideIcon; color: string; tint: string }[] = [
  { id: 'sign', label: 'Sign language', description: 'Signing video with captions', icon: Pointer, color: '#5B21B6', tint: '#EDE7FB' },
  { id: 'audio', label: 'Audio', description: 'Spoken descriptions', icon: Volume2, color: '#1D4ED8', tint: '#E6EEFD' },
  { id: 'picture', label: 'Picture guide', description: 'Calm pictures, step by step', icon: Image, color: '#1F6B43', tint: '#E4F2EA' },
  { id: 'captions', label: 'Large captions', description: 'Big text of everything said', icon: Captions, color: '#9A4A06', tint: '#FBEEDC' },
  { id: 'text', label: 'Text', description: 'Plain text for screen readers and braille', icon: FileText, color: '#334155', tint: '#EAEDF1' },
];

export const formatLabel = (format: Format) => FORMATS.find((f) => f.id === format)?.label ?? format;
