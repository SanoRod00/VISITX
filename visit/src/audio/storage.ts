// Settings kept on this phone. Storage can be blocked (private mode, some
// embedded browsers), so every read and write is guarded and falls back to
// memory for the page's life.
const memory = new Map<string, string>();

export function readSetting(key: string, fallback: string): string {
  try {
    const value = localStorage.getItem(key);
    if (value !== null) return value;
  } catch {
    // blocked: use memory
  }
  return memory.get(key) ?? fallback;
}

export function writeSetting(key: string, value: string): void {
  memory.set(key, value);
  try {
    localStorage.setItem(key, value);
  } catch {
    // blocked: memory only
  }
}
