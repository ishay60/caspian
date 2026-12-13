/** Play one section's chords over and over, with a count-in and a click. */

import { useCallback, useEffect, useRef, useState } from 'react';
import type { ChordAnalysis } from '../types';
import { PlaybackEngine } from './playbackEngine';

export interface LoopState {
  /** Section being looped. */
  s: number;
  /** Chord index sounding now, or null during the count-in. */
  c: number | null;
  /** Count-in beat (1-4) while counting in. */
  count: number | null;
}

export const MIN_BPM = 40;
export const MAX_BPM = 200;

export function useSectionLoop() {
  const engine = useRef<PlaybackEngine | null>(null);
  const [state, setState] = useState<LoopState | null>(null);
  const [bpm, setBpm] = useState(80);
  const [beats, setBeats] = useState(4);
  const [click, setClick] = useState(true);
  const current = useRef<{ s: number; chords: ChordAnalysis[] } | null>(null);

  const stop = useCallback(() => {
    const e = engine.current;
    engine.current = null;
    current.current = null;
    setState(null);
    e?.stop();
  }, []);

  // Must run inside the tap itself: phones only start sound from a user gesture.
  const start = useCallback((s: number, chords: ChordAnalysis[], opts?: { beats?: number }) => {
    engine.current?.stop();
    if (chords.length === 0) return;
    const e = new PlaybackEngine(
      {
        onCursorChange: cur => { if (engine.current === e) setState(st => st && { ...st, c: cur ? cur.barIndex : null, count: cur ? null : st.count }); },
        onCountIn: b => { if (engine.current === e) setState(st => st && { ...st, count: b }); },
      },
      { bpm, volume: 0.5, metronome: click, countIn: true, loopRange: null },
    );
    e.loadChords(chords, opts?.beats ?? beats);
    engine.current = e;
    current.current = { s, chords };
    setState({ s, c: null, count: null });
    e.play();
  }, [bpm, beats, click]);

  useEffect(() => { engine.current?.updateConfig({ bpm }); }, [bpm]);
  useEffect(() => { engine.current?.updateConfig({ metronome: click }); }, [click]);
  useEffect(() => () => engine.current?.destroy(), []);

  const changeBeats = (n: number) => {
    setBeats(n);
    // A new length per chord needs a new timeline: start the same section again.
    if (current.current) start(current.current.s, current.current.chords, { beats: n });
  };

  return { state, bpm, setBpm, beats, setBeats: changeBeats, click, setClick, start, stop };
}

export type SectionLoopApi = ReturnType<typeof useSectionLoop>;

