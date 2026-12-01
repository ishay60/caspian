import type { ChordAnalysis } from '../types';
import { getChordColor } from '../lib/chordColor';

interface Props {
  chord: ChordAnalysis;
  selected: boolean;
  onClick: () => void;
}

/** One chord: symbol in its function colour, roman numeral beneath. */
export function ChordBadge({ chord, selected, onClick }: Props) {
  const color = getChordColor(chord);

  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      aria-label={`${chord.symbol}, ${chord.roman_numeral}`}
      className="relative rounded-[var(--radius-md)] px-2.5 pt-1.5 pb-1 min-w-[3.25rem] cursor-pointer text-center"
      style={{
        border: `1px solid ${selected ? color : 'transparent'}`,
        backgroundColor: selected
          ? `color-mix(in srgb, ${color} 12%, var(--color-surface))`
          : 'transparent',
        transition: 'background-color 120ms ease, border-color 120ms ease',
      }}
      onMouseEnter={e => { if (!selected) e.currentTarget.style.backgroundColor = 'var(--color-surface-2)'; }}
      onMouseLeave={e => { if (!selected) e.currentTarget.style.backgroundColor = 'transparent'; }}
    >
      <span className="block font-semibold text-[1.0625rem] leading-tight" style={{ color }}>
        {chord.symbol}
      </span>
      <span className="block text-xs leading-tight mt-0.5" style={{ color: 'var(--color-neutral)' }}>
        {chord.roman_numeral}
      </span>
    </button>
  );
}
