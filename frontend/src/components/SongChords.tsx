/** Every chord in the song as a guitar diagram, in the order they first appear. */

import { useState } from 'react';
import type { ChordAnalysis, Section } from '../types';
import { chordShape } from '../lib/chordShapes';
import { getGuitarVoicing } from '../lib/musicTheory';
import { getChordColor } from '../lib/chordColor';
import { useWords } from '../lib/settingsContext';
import { ChordBox } from './ChordBox';

function songChords(sections: Section[]): ChordAnalysis[] {
  const seen = new Map<string, ChordAnalysis>();
  for (const s of sections) for (const c of s.chords) if (!seen.has(c.symbol)) seen.set(c.symbol, c);
  return [...seen.values()];
}

export function SongChords({ sections }: { sections: Section[] }) {
  const t = useWords();
  const [open, setOpen] = useState(false);
  const chords = songChords(sections);
  if (chords.length === 0) return null;
  return (
    <section className="mt-4" aria-label={t.songChordsTitle}>
      <button
        type="button" className="ui-btn ui-btn-quiet" aria-expanded={open}
        onClick={() => setOpen(o => !o)} data-testid="song-chords-toggle"
      >
        {open ? t.songChordsHide : t.songChordsShow} ({chords.length})
      </button>
      {open && (
        <ul className="mt-3 flex flex-wrap gap-x-3 gap-y-4" data-testid="song-chords" dir="ltr">
          {chords.map(c => {
            const shape = chordShape(c.symbol);
            const frets = shape ? shape.frets : getGuitarVoicing(c.pitches, c.root);
            const color = getChordColor(c);
            return (
              <li key={c.symbol} className="flex flex-col items-center" data-testid="song-chord">
                <span className="font-bold text-sm" style={{ color }}>{c.symbol}</span>
                <ChordBox
                  frets={frets} rootPc={((c.root % 12) + 12) % 12} color={color} barre={shape?.barre} scale={0.8}
                  label={`${c.symbol}: ${frets.map(f => (f === null ? 'x' : f)).join(' ')}`}
                />
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
