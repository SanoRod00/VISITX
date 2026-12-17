// Prototype data for the phone v3 redesign. DEMO1's stops are the real published ones
// (GET /api/v1/tours/DEMO1); the Explore list mirrors the planned GET /api/v1/tours answer.
// The "City walks" tour is made up, so the prototype can show every group.
import type { Format } from '../../types';

export type ProtoStop = { position: number; title: string; text: string; picture: string; alt: string };

const pic = (file: string) => `/picture-guide/${file}`;

export const TOUR = {
  code: 'DEMO1',
  title: 'Museum highlights',
  venue: 'Kigali Heritage Museum',
};

export const STOPS: ProtoStop[] = [
  {
    position: 1,
    title: 'Welcome and how the visit works',
    text: 'Welcome to the Kigali Heritage Museum. I will show you four stops. Your phone will follow me.',
    picture: pic('kings-palace.jpg'),
    alt: "The King's Palace in Nyanza: a large round house with a woven grass roof and a dark doorway.",
  },
  {
    position: 2,
    title: 'The royal drum',
    text: "This is a royal drum. In old Rwanda, drums were a sign of the king's power. Drummers played them for big events.",
    picture: pic('drums.jpg'),
    alt: 'Traditional Rwandan drums of different sizes, covered in hide and woven fringe.',
  },
  {
    position: 3,
    title: 'The old map of Rwanda',
    text: 'This is an old map of Rwanda. Rwanda has many hills and many lakes. It has no sea.',
    picture: pic('pre-colonial-map.jpg'),
    alt: 'A colour map of pre-colonial Rwanda showing the old kingdoms and states.',
  },
  {
    position: 4,
    title: 'Safety and exits',
    text: 'Here is how to stay safe. Exit signs show the way out. If you hear an alarm, stay with your guide.',
    picture: pic('fire-alarm.jpg'),
    alt: 'A red fire alarm pull station that says Fire, Pull down.',
  },
];

export type TourType = 'museum' | 'park' | 'city' | 'event';

export const TOUR_TYPES: { id: TourType; label: string }[] = [
  { id: 'museum', label: 'Museums' },
  { id: 'park', label: 'Parks and treks' },
  { id: 'city', label: 'City walks' },
  { id: 'event', label: 'Events' },
];

// The shape planned for GET /api/v1/tours: published tours only, no stops.
export const PUBLISHED: { code: string; title: string; venue: string; type: TourType }[] = [
  { code: 'DEMO1', title: 'Museum highlights', venue: 'Kigali Heritage Museum', type: 'museum' },
  { code: 'GOR1', title: 'Gorilla trek briefing', venue: 'Volcanoes demo', type: 'park' },
  { code: 'WALK1', title: 'Nyamirambo morning walk', venue: 'Kigali city centre', type: 'city' },
  { code: 'HACK1', title: 'Hackathon room tour', venue: 'Hackathon venue, KG 572 St, Kigali', type: 'event' },
];

export const SIGN_CLIP: Record<number, string> = {
  1: '/mock-media/sign-s1.mp4',
  2: '/mock-media/sign-s2.mp4',
  3: '/mock-media/sign-s3.mp4',
  4: '/mock-media/sign-s4.mp4',
};

export type { Format };
