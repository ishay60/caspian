// Clockwise from C, each a fifth above the last (https://en.wikipedia.org/wiki/Circle_of_fifths).
export const CIRCLE = ['C', 'G', 'D', 'A', 'E', 'B', 'F#', 'Db', 'Ab', 'Eb', 'Bb', 'F'];

/** Clockwise steps from C: 7 semitones per step, and 7 is its own inverse mod 12. */
export function circlePosition(pitch: number): number {
  return (((pitch * 7) % 12) + 12) % 12;
}
