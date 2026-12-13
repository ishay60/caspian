import type { ModeInfo, ModeName } from '../types';
import type { Translations } from './i18n';
import { pitchToName, transposePitch } from './transpose';

/** The mode's name in the UI language ("Phrygian dominant (Freygish)" for the Jewish scale). */
export function modeName(mode: ModeName, t: Translations): string {
  return mode === 'phrygian_dominant' ? t.phrygian_dominant_short : t[mode];
}

/** "D Mixolydian", "E Phrygian dominant (Freygish)". */
export function modeText(info: ModeInfo, t: Translations): string {
  return t.modeHeard.replace('{tonic}', info.tonic_name).replace('{mode}', modeName(info.mode, t));
}

/** The Learn page section for one mode. */
export function modeAnchor(mode: ModeName): string {
  return `#learn-mode-${mode}`;
}

/** The reading moved with the song (the mode's home chord moves too). */
export function transposeMode(info: ModeInfo | null | undefined, semitones: number, flats: boolean): ModeInfo | null | undefined {
  if (!info || semitones === 0) return info;
  const tonic = transposePitch(info.tonic, semitones);
  return { ...info, tonic, tonic_name: pitchToName(tonic, flats) };
}
