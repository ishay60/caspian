/** Guitar chord diagram: the common shape for the chord, then other voicings. */

import { useState, useEffect } from 'react';
import { getGuitarVoicing } from '../lib/musicTheory';
import { fetchUberchordVoicings, type UberchordVoicing } from '../lib/uberchord';
import { chordShape } from '../lib/chordShapes';
import { useWords } from '../lib/settingsContext';
import { ChordBox } from './ChordBox';

interface Props {
  pitches: number[];
  root: number;
  color: string;
  /** If provided, fetches real voicings from Uberchord API. */
  symbol?: string;
}

export function GuitarDiagram({ pitches, root, color, symbol }: Props) {
  const t = useWords();
  const [uberVoicings, setUberVoicings] = useState<UberchordVoicing[]>([]);
  const [voicingIndex, setVoicingIndex] = useState(0);

  useEffect(() => {
    if (!symbol) return;
    let cancelled = false;
    fetchUberchordVoicings(symbol).then(v => {
      if (!cancelled) { setUberVoicings(v); setVoicingIndex(0); }
    });
    return () => { cancelled = true; };
  }, [symbol]);

  // The shape players learn first (open or barre); a computed voicing when the
  // chord has no standard shape; then the voicings Uberchord knows.
  const shape = symbol ? chordShape(symbol) : null;
  const first = shape ? shape.frets : getGuitarVoicing(pitches, root);
  const allVoicings: (number | null)[][] = [first];
  for (const uv of uberVoicings) {
    if (uv.frets.length === 6 && uv.frets.join() !== first.join()) allVoicings.push(uv.frets);
  }

  const safeIndex = Math.min(voicingIndex, allVoicings.length - 1);
  const voicing = allVoicings[safeIndex];
  const hasMultiple = allVoicings.length > 1;

  const prev = () => setVoicingIndex(i => (i - 1 + allVoicings.length) % allVoicings.length);
  const next = () => setVoicingIndex(i => (i + 1) % allVoicings.length);

  const neutral = 'var(--color-neutral)';
  const labelText = safeIndex === 0 ? (shape ? t.voicingCommon : t.voicingComputed) : `${t.voicingOther} ${safeIndex}`;

  return (
    <div className="inline-flex flex-col items-center gap-0.5" data-testid="guitar-diagram">
      <ChordBox
        frets={voicing}
        rootPc={((root % 12) + 12) % 12}
        color={color}
        barre={safeIndex === 0 ? shape?.barre : undefined}
        label={symbol ? `${symbol}: ${voicing.map(f => (f === null ? 'x' : f)).join(' ')}` : undefined}
      />
      {hasMultiple ? (
        <div className="flex items-center gap-1.5" style={{ color: neutral }}>
          <button type="button" onClick={prev} className="w-7 h-7 flex items-center justify-center rounded text-xs cursor-pointer" style={{ color: neutral }} aria-label={t.voicingPrev}>&#9664;</button>
          <span className="text-xs font-medium min-w-[52px] text-center select-none">{labelText}</span>
          <button type="button" onClick={next} className="w-7 h-7 flex items-center justify-center rounded text-xs cursor-pointer" style={{ color: neutral }} aria-label={t.voicingNext}>&#9654;</button>
        </div>
      ) : (
        <span className="text-xs" style={{ color: neutral }}>{labelText}</span>
      )}
    </div>
  );
}
