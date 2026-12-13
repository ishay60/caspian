import { useState } from 'react';
import type { HarmonicFunction } from '../lib/chordColor';
import { colourKeyEntries } from '../lib/chordColor';
import { useSettings } from '../lib/settingsContext';
import { FunctionMark } from './FunctionMark';

interface Props {
  /** How many chords of the song have each function (unused ones are dimmed). */
  counts: Record<HarmonicFunction, number>;
  /** The selected chord's function, marked in the key. */
  active?: HarmonicFunction | null;
}

/**
 * What each chord colour means, kept beside the sheet on wide screens so the
 * colours never need looking up. Every colour the sheet can show is listed,
 * the neutral "non-diatonic" one included. Compact by default (names, two
 * columns) so the chord inspector below stays in view; the meanings open
 * on demand, and each name shows its meaning on hover.
 */
export function ColourKey({ counts, active }: Props) {
  const { t } = useSettings();
  const [open, setOpen] = useState(false);
  const entries = colourKeyEntries(t);
  return (
    <section aria-label={t.colourKey} className="colour-key rounded-[12px] border px-3.5 py-2.5" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
      <div className="flex items-center justify-between gap-2">
        <h2 className="label m-0" style={{ color: 'var(--color-text-secondary)' }}>{t.colourKey}</h2>
        <button type="button" className="text-xs underline cursor-pointer" style={{ color: 'var(--color-text-secondary)', background: 'none', border: 0 }} aria-expanded={open} onClick={() => setOpen(o => !o)}>
          {open ? t.hideMeanings : t.showMeanings}
        </button>
      </div>
      <ul className={`mt-2 text-[0.8125rem] leading-snug ${open ? 'space-y-1.5' : 'grid grid-cols-2 gap-x-3 gap-y-1'}`}>
        {entries.map(f => {
          const used = counts[f.id] > 0;
          return (
            <li
              key={f.id}
              data-testid={`colour-key-${f.id}`}
              title={open ? undefined : f.def}
              className="grid grid-cols-[0.9rem_1fr] gap-x-2 items-baseline rounded-[6px] px-1 -mx-1"
              style={{
                backgroundColor: active === f.id ? 'var(--color-surface-2)' : undefined,
              }}
            >
              <span aria-hidden className="block h-[0.7rem] w-[0.9rem] rounded-[2px] translate-y-[1px]" style={{ backgroundColor: f.color, opacity: used || active === f.id ? 1 : 0.4 }} />
              <div>
                <strong className="inline-flex items-center gap-1 font-semibold" style={{ color: used || active === f.id ? f.color : 'var(--color-text-secondary)' }}>
                  {f.name}<FunctionMark fn={f.id} size={8} color={f.color} />
                  {used && <span className="tabular font-normal" style={{ color: 'var(--color-neutral)' }}>{counts[f.id]}</span>}
                </strong>
                <span className={open ? 'block m-0' : 'sr-only'} style={{ color: 'var(--color-text-secondary)' }}>{f.def}</span>
              </div>
            </li>
          );
        })}
      </ul>
      <a href="#learn" className="mt-2 inline-block text-xs underline" style={{ color: 'var(--color-text-secondary)' }} data-testid="colour-key-learn">
        {t.learnColours}
      </a>
    </section>
  );
}
