import { USE_MOCKS } from './config';
import { fetchTourResponse } from './engine/adapter';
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

  // The real engine (src/engine/adapter.ts): same origin, same headers.
  try {
    return await fetchTourResponse(code);
  } catch (error) {
    const status = (error as { status?: number }).status;
    if (status === 404 || status === 422) throw new TourNotFoundError();
    throw error;
  }
}
