import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import type { Format } from '../types';

export type TextScale = 1 | 1.25 | 1.5 | 2;

type Settings = {
  format: Format | null;
  calm: boolean;
  textScale: TextScale;
  soundAlerts: boolean;
  visitorId: string;
};

type SettingsContextValue = Settings & {
  update: (changes: Partial<Settings>) => void;
};

const STORAGE_KEY = 'visitx.settings';

function load(): Settings {
  const fallback: Settings = {
    format: null,
    calm: false,
    textScale: 1,
    soundAlerts: false,
    visitorId: `v${Math.random().toString(36).slice(2, 8)}`,
  };
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved ? { ...fallback, ...JSON.parse(saved) } : fallback;
  } catch {
    return fallback;
  }
}

const SettingsContext = createContext<SettingsContextValue | null>(null);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(load);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Private browsing can block storage; the app still works for this visit.
    }
    const root = document.documentElement;
    root.style.fontSize = `${settings.textScale * 100}%`;
    root.dataset.calm = String(settings.calm);
    root.dataset.largeText = String(settings.textScale >= 1.5);
  }, [settings]);

  const update = (changes: Partial<Settings>) => setSettings((s) => ({ ...s, ...changes }));

  return <SettingsContext.Provider value={{ ...settings, update }}>{children}</SettingsContext.Provider>;
}

export function useSettings() {
  const ctx = useContext(SettingsContext);
  if (!ctx) throw new Error('useSettings must be inside SettingsProvider');
  return ctx;
}
