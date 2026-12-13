import type { ChordAnalysis, Key } from '../types';
import type { Translations } from '../lib/i18n';
import { useSettings } from '../lib/settingsContext';
import { localizeDetail } from '../lib/localizeDetail';
import { orderByChoice, useBorrowedChoice } from '../lib/borrowedChoice';

interface Props {
  chord: ChordAnalysis;
  /** The song's key, so the user's pick of borrowing source is shown first. */
  keyInfo?: Key | null;
}

function getTypeLabel(type: string, t: Translations): string {
  const labels: Record<string, string> = {
    chromatic_approach_from: t.chromatic_approach_from,
    chromatic_approach_to: t.chromatic_approach_to,
    rootless_dom7b9: t.rootless_dom7b9,
    common_tone_dim: t.common_tone_dim,
    borrowed: t.borrowedChord,
    secondary_dominant: t.secondary_dominant,
    tritone_substitution: t.tritone_substitution,
    backdoor_dominant: t.backdoor_dominant,
    related_ii: t.related_ii,
    dominant: t.dominant_interp,
    chromatic_mediant: t.chromatic_mediant,
    dominant_augmented: t.dominant_augmented,
    secondary_dominant_aug: t.secondary_dominant_aug,
    common_tone_aug: t.common_tone_aug,
    chromatic_approach: t.chromatic_approach,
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

export function InterpretationPanel({ chord, keyInfo = null }: Props) {
  const { t, language } = useSettings();
  const choice = useBorrowedChoice(keyInfo, chord.symbol);
  if (chord.interpretations.length === 0) return null;

  return (
    <div className="grid grid-cols-[4rem_1fr] gap-x-3 py-2 border-t first:border-t-0" style={{ borderColor: 'var(--color-border)' }}>
      <div className="font-semibold" style={{ color: 'var(--color-text)' }}>{chord.symbol}</div>
      <ul className="space-y-1.5">
        {orderByChoice(chord.interpretations, choice).map((interp, i) => (
          <li key={i} className="text-sm">
            <span className="font-semibold" style={{ color: getTypeColor(interp.type) }}>{getTypeLabel(interp.type, t)}</span>
            <span className="tabular" style={{ color: 'var(--color-neutral)' }}> {Math.round(interp.confidence * 100)}%</span>
            <span style={{ color: 'var(--color-text-secondary)' }}> {localizeDetail(interp.detail, language)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
