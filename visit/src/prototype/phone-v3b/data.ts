// TREK1 as published (docs/demo/gorilla-trekking.json), with its writer's notes removed as the
// cloud removes them.
export const TOUR = {
  code: 'TREK1',
  title: 'Gorilla trekking briefing',
  venue: 'Volcanoes National Park (demo)',
  stops: 6,
  packBytes: 1_840_000,
};

export type Level = 1 | 2 | 3;
export type Area = { name: string; photo: string; description: string; loud: Level; bright: Level; busy: Level };

export const AREAS: Area[] = [
  {
    name: 'Briefing hut',
    photo: '',
    description: 'You meet your group and the ranger here. It is outdoors, under a roof, and can be busy.',
    loud: 2,
    bright: 2,
    busy: 3,
  },
  {
    name: 'Forest walk',
    photo: '/media/gor1-picture-s1.svg',
    description: 'About one hour on a muddy, steep path through shaded forest. The ranger walks in front.',
    loud: 1,
    bright: 1,
    busy: 2,
  },
  {
    name: 'Gorilla family',
    photo: '/media/gor1-picture-s2.svg',
    description: 'One hour with the family, seven metres away. Everyone is very quiet; gorillas may make sudden sounds.',
    loud: 2,
    bright: 1,
    busy: 2,
  },
];

export const QUIET_SPACE =
  'The bench behind the briefing hut. Tell the ranger and you can rest there before or after the walk.';

// The engine's fire alert text (state/tour.tsx).
export const ALERT = {
  title: 'Fire alarm',
  message: 'A fire alarm may be sounding. Look for staff and follow them to the exit.',
};
