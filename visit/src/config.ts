// Switch to Sano's real server by setting VITE_USE_MOCKS=false in visit/.env
export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS !== 'false';

export const API_BASE = import.meta.env.VITE_API_BASE ?? '';
