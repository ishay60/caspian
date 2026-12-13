import { createContext } from 'react';

/** The timing of a tab written from a recording (beta): its tempo and each column's 16th within its bar.
 *  The tab player plays it with this timing while the tab is unchanged. */
export interface RecordingRhythm { bpm: number; starts: number[] }

export const RecordingRhythmContext = createContext<RecordingRhythm | null>(null);
