import { useEffect, useState } from 'react';
import { getStopMedia } from '../../engine';
import type { Format } from '../../types';

// Returns a playable URL from the trip pack, or null if this stop has no file for the format.
export function useStopMedia(stopId: string, format: Format) {
  const [url, setUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getStopMedia(stopId, format)
      .then((u) => !cancelled && setUrl(u))
      .catch(() => !cancelled && setUrl(null))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [stopId, format]);

  return { url, loading };
}
