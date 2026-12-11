import type { TourResponse } from '../types';

export const MOCK_JOIN_CODE = 'GOR1';

export const mockTour: TourResponse = {
  tour: {
    id: 't1',
    title: 'Gorilla trek briefing',
    venue: 'Volcanoes demo',
    signLanguage: 'asl',
  },
  sessionId: 'demo-session',
  stops: [
    {
      id: 's1',
      position: 1,
      title: 'Welcome and today’s plan',
      text: 'Welcome to Volcanoes National Park. Today we walk for about one hour to reach a gorilla family. We spend one hour with them, then walk back together.',
      simpleText: 'We walk to the gorillas. We stay one hour. Then we walk back.',
      markerId: 1,
      status: 'ready',
      media: {
        sign: { url: '/mock-media/sign-s1.mp4', bytes: 812000 },
        audio: { url: '/mock-media/audio-s1.mp3', bytes: 96000 },
        picture: {
          url: '/mock-media/picture-s1.svg',
          bytes: 4000,
          steps: ['We walk together', 'About one hour', 'Then we meet the gorillas'],
        },
      },
    },
    {
      id: 's2',
      position: 2,
      title: 'Stay 7 metres away',
      text: 'Always stay at least seven metres from the gorillas. If a gorilla comes closer, slowly step back. Never touch them.',
      simpleText: 'Stay far from the gorillas. Seven metres.',
      markerId: 2,
      status: 'ready',
      media: {
        sign: { url: '/mock-media/sign-s2.mp4', bytes: 790000 },
        audio: { url: '/mock-media/audio-s2.mp3', bytes: 88000 },
        picture: {
          url: '/mock-media/picture-s2.svg',
          bytes: 4000,
          steps: ['Stand back', 'Seven metres', 'Stay calm'],
        },
      },
    },
    {
      id: 's3',
      position: 3,
      title: 'How to behave near the gorillas',
      text: 'Speak quietly and move slowly. Do not point or stare into their eyes. If a gorilla charges, crouch down, look away and stay still. The ranger will guide you.',
      simpleText: 'Be quiet. Move slowly. If a gorilla runs at you, crouch and stay still.',
      markerId: 3,
      status: 'ready',
      media: {
        sign: { url: '/mock-media/sign-s3.mp4', bytes: 905000 },
        audio: { url: '/mock-media/audio-s3.mp3', bytes: 101000 },
        picture: {
          url: '/mock-media/picture-s3.svg',
          bytes: 4000,
          steps: ['Speak softly', 'Move slowly', 'Crouch and look away'],
        },
      },
    },
    {
      id: 's4',
      position: 4,
      title: 'Photos, noise and health',
      text: 'Photos are allowed without flash. Keep your phone on silent. If you feel sick or have a cold, tell the ranger now, because gorillas can catch human illnesses.',
      simpleText: 'Photos are OK. No flash. Phone on silent. Tell the ranger if you feel sick.',
      markerId: 4,
      status: 'ready',
      media: {
        sign: { url: '/mock-media/sign-s4.mp4', bytes: 840000 },
        audio: { url: '/mock-media/audio-s4.mp3', bytes: 92000 },
        picture: {
          url: '/mock-media/picture-s4.svg',
          bytes: 4000,
          steps: ['Photos without flash', 'Phone on silent', 'Feeling sick? Tell the ranger'],
        },
      },
    },
  ],
  visitInfo: {
    quietSpace: 'The bench behind the briefing hut. Tell the ranger and you can rest there at any time.',
    areas: [
      {
        name: 'Briefing hut',
        photo: '/mock-media/picture-s1.svg',
        description: 'You meet your group and the ranger here. It is outdoors and under a roof.',
        loud: 2,
        bright: 2,
        busy: 3,
      },
      {
        name: 'Forest walk',
        photo: '/mock-media/picture-s2.svg',
        description: 'A walk of about one hour on a muddy path. The ranger walks in front.',
        loud: 1,
        bright: 1,
        busy: 2,
      },
      {
        name: 'Gorilla family',
        photo: '/mock-media/picture-s3.svg',
        description: 'Everyone stays very quiet. Gorillas may make sudden sounds.',
        loud: 2,
        bright: 1,
        busy: 2,
      },
    ],
  },
};
