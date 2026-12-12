// The real engine and the VisitX cloud by default. Teta's mocks (join code
// GOR1, no cloud) only with VITE_USE_MOCKS=true in visit/.env.
export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === 'true';

export const API_BASE = import.meta.env.VITE_API_BASE ?? '';
