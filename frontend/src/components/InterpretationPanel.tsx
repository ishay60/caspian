import type { ChordAnalysis } from '../types';
import type { Translations } from '../lib/i18n';
import { useSettings } from '../lib/settingsContext';

interface Props {
  chord: ChordAnalysis;
}

function getTypeLabel(type: string, t: Translations): string {
  const labels: Record<string, string> = {
    chromatic_approach_from: t.chromatic_approach_from,
    chromatic_approach_to: t.chromatic_approach_to,
    rootless_dom7b9: t.rootless_dom7b9,
    common_tone_dim: t.common_tone_dim,
    borrowed: t.borrowedChord,
    secondary_dominant: t.secondary_dominant,
  };
  return labels[type] ?? type;
}

function getTypeColor(type: string): string {
  if (type.startsWith('chromatic') || type === 'rootless_dom7b9' || type === 'common_tone_dim')
    return 'var(--color-diminished)';
  if (type === 'borrowed') return 'var(--color-borrowed)';
  if (type === 'secondary_dominant') return 'var(--color-secondary-dom)';
  return 'var(--color-neutral)';
}

export function InterpretationPanel({ chord }: Props) {
  const { t } = useSettings();
  if (chord.interpretations.length === 0) return null;

  return (
    <div className="grid grid-cols-[4rem_1fr] gap-x-3 py-2 border-t first:border-t-0" style={{ borderColor: 'var(--color-border)' }}>
      <div className="font-semibold" style={{ color: 'var(--color-text)' }}>{chord.symbol}</div>
      <ul className="space-y-1.5">
        {chord.interpretations.map((interp, i) => (
          <li key={i} className="text-sm">
            <span className="font-semibold" style={{ color: getTypeColor(interp.type) }}>{getTypeLabel(interp.type, t)}</span>
            <span className="tabular" style={{ color: 'var(--color-neutral)' }}> {Math.round(interp.confidence * 100)}%</span>
            <span style={{ color: 'var(--color-text-secondary)' }}> {interp.detail}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
