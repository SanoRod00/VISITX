import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';

const FADE_MS = 450;

type Layer<T> = { key: string; item: T; failed: boolean; on: boolean };

type Props<T> = {
  // A new key fades the old item out and the new one in, in the same box.
  itemKey: string;
  item: T;
  // An image to load before the fade starts, so it never fades in half drawn. null: none to show.
  waitFor?: string | null;
  className?: string;
  // Draws any item, the outgoing one included.
  render: (item: T, failed: boolean) => ReactNode;
};

function calm() {
  return (
    document.documentElement.dataset.calm === 'true' ||
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

export function Crossfade<T>({ itemKey, item, waitFor, className, render }: Props<T>) {
  const [layers, setLayers] = useState<Layer<T>[]>([]);
  const latestItem = useRef(item);
  useLayoutEffect(() => {
    latestItem.current = item;
  });

  // Only the latest key may land: an older load that finishes late is dropped.
  useEffect(() => {
    let cancelled = false;
    const land = (failed: boolean) => {
      if (cancelled) return;
      const next = latestItem.current;
      setLayers((prev) => {
        if (prev.length === 0) return [{ key: itemKey, item: next, failed, on: true }];
        const top = prev[prev.length - 1];
        if (top.key === itemKey) return prev;
        // Keep just the one on top as the outgoing layer, so rapid taps never stack images.
        return [
          { ...top, on: false },
          { key: itemKey, item: next, failed, on: calm() },
        ];
      });
    };
    if (waitFor) {
      const img = new Image();
      img.onload = () => land(false);
      img.onerror = () => land(true);
      img.src = waitFor;
    } else {
      queueMicrotask(() => land(waitFor === null));
    }
    return () => {
      cancelled = true;
    };
  }, [itemKey, waitFor]);

  const top = layers[layers.length - 1];

  // Turn the new layer on a frame after it mounts, so its opacity transition runs.
  useEffect(() => {
    if (!top || top.on) return;
    const frame = requestAnimationFrame(() =>
      setLayers((prev) => prev.map((l, i) => (i === prev.length - 1 ? { ...l, on: true } : l))),
    );
    return () => cancelAnimationFrame(frame);
  }, [top]);

  // Remove the outgoing layer once it has faded.
  useEffect(() => {
    if (layers.length < 2 || !top?.on) return;
    const timer = window.setTimeout(() => setLayers((prev) => prev.slice(-1)), calm() ? 0 : FADE_MS + 50);
    return () => window.clearTimeout(timer);
  }, [layers, top]);

  return (
    <div className={`crossfade ${className ?? ''}`}>
      {layers.map((l, i) => {
        const current = i === layers.length - 1;
        return (
          <div
            key={l.key}
            className={`crossfade-layer${l.on ? ' is-on' : ''}${current ? '' : ' is-out'}`}
            aria-hidden={current ? undefined : true}
            inert={current ? undefined : true}
          >
            {render(current && l.key === itemKey ? item : l.item, l.failed)}
          </div>
        );
      })}
    </div>
  );
}
