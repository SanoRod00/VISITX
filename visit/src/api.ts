import { USE_MOCKS } from './config';
import { fetchTourResponse } from './engine/adapter';
import { DEFAULT_API, getJson } from './engine/api';
import { MOCK_JOIN_CODE, mockTour } from './mocks/data';
import type { PublishedTour, TourResponse } from './types';

export class TourNotFoundError extends Error {}

export async function fetchTour(joinCode: string): Promise<TourResponse> {
  const code = joinCode.trim().toUpperCase();

  if (USE_MOCKS) {
    await new Promise((resolve) => setTimeout(resolve, 500));
    if (code !== MOCK_JOIN_CODE) throw new TourNotFoundError();
    return mockTour;
  }

  // The real engine (src/engine/adapter.ts): same origin, same headers.
  try {
    return await fetchTourResponse(code);
  } catch (error) {
    const status = (error as { status?: number }).status;
    if (status === 404 || status === 422) throw new TourNotFoundError();
    throw error;
  }
}

// Explore: every published tour (GET /api/v1/tours). Read-only, no session.
export async function fetchPublishedTours(signal?: AbortSignal): Promise<PublishedTour[]> {
  if (USE_MOCKS) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return [{ code: MOCK_JOIN_CODE, title: mockTour.tour.title, venue: mockTour.tour.venue, type: 'park' }];
  }
  const answer = await getJson<{ tours: PublishedTour[] }>(`${DEFAULT_API}/tours`, signal);
  return answer.tours;
}
