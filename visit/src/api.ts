import { API_BASE, USE_MOCKS } from './config';
import { MOCK_JOIN_CODE, mockTour } from './mocks/data';
import type { TourResponse } from './types';

export class TourNotFoundError extends Error {}

export async function fetchTour(joinCode: string): Promise<TourResponse> {
  const code = joinCode.trim().toUpperCase();

  if (USE_MOCKS) {
    await new Promise((resolve) => setTimeout(resolve, 500));
    if (code !== MOCK_JOIN_CODE) throw new TourNotFoundError();
    return mockTour;
  }

  const res = await fetch(`${API_BASE}/api/tours/${encodeURIComponent(code)}`);
  if (res.status === 404) throw new TourNotFoundError();
  if (!res.ok) throw new Error(`Server error ${res.status}`);
  return res.json();
}
