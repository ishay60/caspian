/** Play one section's chords over and over, with a count-in and a click, to practise it. */

import { Minus, Plus, Repeat, Square } from 'lucide-react';
import type { ChordAnalysis } from '../types';
import { useWords } from '../lib/settingsContext';
import { MAX_BPM, MIN_BPM, type SectionLoopApi } from '../lib/useSectionLoop';

/** The Loop button beside a section's name. */
export function LoopButton({ loop, s, chords }: { loop: SectionLoopApi; s: number; chords: ChordAnalysis[] }) {
  const t = useWords();
  const on = loop.state?.s === s;
  if (chords.length === 0) return null;
  return (
    <button
      type="button"
      className="ui-btn ui-btn-quiet"
      style={{ minHeight: '1.9rem', fontSize: '0.8125rem' }}
      aria-pressed={on}
      data-testid="section-loop"
      onClick={() => (on ? loop.stop() : loop.start(s, chords))}
    >
      {on ? <Square size={13} aria-hidden /> : <Repeat size={14} aria-hidden />}
      {on ? t.loopStop : t.loopSection}
    </button>
  );
}

/** Tempo, beats per chord and click, shown under the section being looped. */
export function LoopControls({ loop }: { loop: SectionLoopApi }) {
  const t = useWords();
  if (!loop.state) return null;
  const step = (d: number) => loop.setBpm(b => Math.min(MAX_BPM, Math.max(MIN_BPM, b + d)));
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm" data-testid="loop-controls" role="group" aria-label={t.loopSection}>
      <span className="inline-flex items-center gap-1" dir="ltr">
        <button type="button" className="ui-btn ui-btn-quiet ui-btn-square" onClick={() => step(-5)} aria-label={t.loopSlower} disabled={loop.bpm <= MIN_BPM}><Minus size={14} aria-hidden /></button>
        <span className="tabular min-w-[4.5rem] text-center" data-testid="loop-bpm" aria-live="polite">{loop.bpm} BPM</span>
        <button type="button" className="ui-btn ui-btn-quiet ui-btn-square" onClick={() => step(5)} aria-label={t.loopFaster} disabled={loop.bpm >= MAX_BPM}><Plus size={14} aria-hidden /></button>
      </span>
      <label className="inline-flex items-center gap-1">
        {t.loopBeats}
        <select value={loop.beats} onChange={e => loop.setBeats(Number(e.target.value))} data-testid="loop-beats">
          {[1, 2, 3, 4, 6, 8].map(n => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <label className="inline-flex items-center gap-1">
        <input type="checkbox" checked={loop.click} onChange={e => loop.setClick(e.target.checked)} />
        {t.loopClick}
      </label>
      {loop.state.count !== null && (
        <span className="font-bold tabular" data-testid="loop-count" style={{ color: 'var(--color-accent)' }}>{loop.state.count}…</span>
      )}
    </div>
  );
}
