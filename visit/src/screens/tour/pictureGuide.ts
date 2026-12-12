// The Picture guide's pictures, by stop position. Swap a picture by replacing its file in
// public/picture-guide/ or by editing this list; the cloud's tour data is not involved.
export type GuidePicture = { src: string; alt: string };

const dir = `${import.meta.env.BASE_URL}picture-guide/`;

export const PICTURE_GUIDE: Record<number, [GuidePicture, GuidePicture]> = {
  1: [
    {
      src: `${dir}kings-palace.jpg`,
      alt: "The King's Palace in Nyanza: a large round house with a woven grass roof and a dark doorway.",
    },
    {
      src: `${dir}palace-courtyard.jpg`,
      alt: 'The palace courtyard: woven reed fences and round grass-roofed houses under a blue sky.',
    },
  ],
  2: [
    {
      src: `${dir}intore-dancer.jpg`,
      alt: 'A smiling Intore dancer in a white and blue costume, one hand raised, next to a drum.',
    },
    {
      src: `${dir}drums.jpg`,
      alt: 'Traditional Rwandan drums of different sizes, covered in hide and woven fringe.',
    },
  ],
  3: [
    {
      src: `${dir}pre-colonial-map.jpg`,
      alt: 'A colour map of pre-colonial Rwanda showing the old kingdoms and states.',
    },
    {
      src: `${dir}rwanda-burundi-map.jpg`,
      alt: 'A map of Rwanda and Burundi with lakes, towns and borders.',
    },
  ],
  4: [
    {
      src: `${dir}danger-zone.jpg`,
      alt: 'A yellow warning sign with a skull that says Danger zone.',
    },
    {
      src: `${dir}fire-alarm.jpg`,
      alt: 'A red fire alarm pull station that says Fire, Pull down.',
    },
  ],
};

// [Sano] These photos belong to the DEMO1 tour only; every other tour shows its own picture.
const PICTURE_GUIDE_TOUR = 'DEMO1';

export function guidePictures(joinCode: string, position: number): GuidePicture[] | undefined {
  return joinCode.toUpperCase() === PICTURE_GUIDE_TOUR ? PICTURE_GUIDE[position] : undefined;
}

// A stop with no entry falls back to its own single picture, so Next moves straight on.
export function pictureCount(joinCode: string, position: number): number {
  return guidePictures(joinCode, position)?.length ?? 1;
}
