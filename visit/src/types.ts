export type Format = 'sign' | 'audio' | 'picture' | 'captions' | 'text';

export type MediaFile = { url: string; bytes?: number };

export type Stop = {
  id: string;
  position: number;
  title: string;
  text: string;
  simpleText: string;
  markerId?: number | null;
  status?: 'draft' | 'approved' | 'ready';
  media: {
    sign?: MediaFile;
    audio?: MediaFile;
    picture?: MediaFile & { steps: string[] };
  };
};

export type Tour = {
  id: string;
  title: string;
  venue: string;
  signLanguage: string;
};

export type Level = 1 | 2 | 3;

export type VisitArea = {
  name: string;
  photo: string;
  description: string;
  loud: Level;
  bright: Level;
  busy: Level;
};

export type VisitInfo = {
  areas: VisitArea[];
  quietSpace: string;
};

export type TourResponse = {
  tour: Tour;
  stops: Stop[];
  // Not in SPEC yet: the visitor needs the live session id to follow the guide.
  sessionId?: string;
  visitInfo?: VisitInfo;
};

export type ConnectionStatus = 'live' | 'reconnecting' | 'offline';

export type AlertMessage = { type: string; message: string };

export type CaptionMessage = { text: string; final: boolean };

// GET /api/v1/tours (docs/SPEC.md): what Explore lists. A tour without a type is "other".
export type TourType = 'museum' | 'park' | 'city-walk' | 'event' | 'other';

export type PublishedTour = { code: string; title: string; venue: string; type: TourType };
