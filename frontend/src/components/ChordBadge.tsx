import type { ChordAnalysis } from '../types';
import { getChordColor, getChordFunction, harmonicFunctions } from '../lib/chordColor';
import { useSettings } from '../lib/settingsContext';
import { FunctionMark } from './FunctionMark';
import { modeName } from '../lib/modes';

interface Props {
  chord: ChordAnalysis;
  selected: boolean;
  onClick: () => void;
}

/** One chord: symbol in its function colour, roman numeral and function mark beneath. */
export function ChordBadge({ chord, selected, onClick }: Props) {
  const { t } = useSettings();
  const color = getChordColor(chord);
  const fn = getChordFunction(chord);
  const fnName = harmonicFunctions(t).find(f => f.id === fn)?.name ?? t.otherNonDiatonic;
  // In a section that moves through keys, number the chord in its own key (D7 = V7 in G).
  const local = chord.local_numeral && chord.local_key ? chord.local_key.root_name : null;
  const numeral = local ? chord.local_numeral! : chord.roman_numeral;

  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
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
        {chord.mode_signature && (
          <span aria-hidden data-testid="mode-signature-mark" title={t.modeSignatureShort.replace('{mode}', modeName(chord.mode_signature, t))}
                className="inline-block align-super ms-0.5 rounded-full" style={{ width: 5, height: 5, backgroundColor: 'currentColor', opacity: 0.7 }} />
        )}
      </span>
      <span className="flex items-center justify-center gap-1 text-xs leading-tight mt-0.5" style={{ color: 'var(--color-neutral)' }}>
        <span dir="ltr">{numeral}{local && <span style={{ fontSize: '0.85em', opacity: 0.8 }}>/{local}</span>}</span>
        <FunctionMark fn={fn} size={9} color={color} />
        <span className="sr-only">{local ? ` ${t.inKey} ${local}` : ''}, {fnName}{chord.mode_signature ? `, ${t.modeSignatureShort.replace('{mode}', modeName(chord.mode_signature, t))}` : ''}</span>
      </span>
    </button>
  );
}
