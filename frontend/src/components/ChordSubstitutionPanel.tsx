import { useState, useEffect } from 'react';
import type { ChordSubstitution } from '../types';
import { getChordSubstitutions } from '../api';
import { useSettings } from '../lib/settingsContext';

interface ChordSubstitutionPanelProps {
  chordSymbol: string;
  keyRootName: string;
  keyMode: string;
  prevChord?: string;
  nextChord?: string;
  onApplySubstitution?: (newChord: string) => void;
}

function formatSubType(subType: string): string {
  const text = subType.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const VISIBLE = 4;

export function ChordSubstitutionPanel({
  chordSymbol,
  keyRootName,
  keyMode,
  prevChord,
  nextChord,
  onApplySubstitution,
}: ChordSubstitutionPanelProps) {
  const [substitutions, setSubstitutions] = useState<ChordSubstitution[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const { t } = useSettings();

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setSubstitutions([]);
    setShowAll(false);

    getChordSubstitutions(chordSymbol, keyRootName, keyMode, prevChord, nextChord)
      .then(subs => {
        if (!cancelled) {
          setSubstitutions(subs);
          setLoading(false);
        }
      })
      .catch(err => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load substitutions');
          setLoading(false);
        }
      });

    return () => { cancelled = true; };
  }, [chordSymbol, keyRootName, keyMode, prevChord, nextChord]);

  const visible = showAll ? substitutions : substitutions.slice(0, VISIBLE);

  return (
    <section aria-labelledby="subs-heading" className="space-y-2">
      <h3 id="subs-heading" className="text-sm font-semibold">{t.substitutions}</h3>

      {loading && (
        <p className="text-sm py-1" style={{ color: 'var(--color-neutral)' }} aria-live="polite">
          {t.findingSubstitutions}
        </p>
      )}

      {error && (
        <p className="text-sm py-1" style={{ color: 'var(--color-diminished)' }}>
          Couldn’t load substitutions: {error}
        </p>
      )}

      {!loading && !error && substitutions.length === 0 && (
        <p className="text-sm py-1" style={{ color: 'var(--color-neutral)' }}>
          {t.noSubstitutions}
        </p>
      )}

      {!loading && substitutions.length > 0 && (
        <ul className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
          {visible.map((sub, i) => (
            <li key={i} className="py-2.5 grid grid-cols-[3.5rem_1fr_auto] gap-x-3 items-start" style={{ borderColor: 'var(--color-border)' }}>
              <span className="font-semibold text-base leading-snug">{sub.symbol}</span>
              <div className="min-w-0">
                <div className="text-sm font-medium leading-snug">
                  {formatSubType(sub.sub_type)}
                  <span className="tabular font-normal" style={{ color: 'var(--color-neutral)' }}>
                    {' '}{Math.round(sub.confidence * 100)}%
                  </span>
                </div>
                <p className="text-sm leading-snug mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                  {sub.reasoning}
                </p>
                <p className="text-xs mt-1 tabular" style={{ color: 'var(--color-neutral)' }}>
                  <span title="Notes shared with the original chord">{sub.common_tone_count} common tones</span>
                  <span aria-hidden>, </span>
                  <span title="Total semitones the voices move">voice movement {sub.voice_leading_distance}</span>
                </p>
              </div>
              {onApplySubstitution && (
                <button
                  type="button"
                  className="ui-btn"
                  style={{ minHeight: '2rem', fontSize: '0.8125rem' }}
                  onClick={() => onApplySubstitution(sub.symbol)}
                  aria-label={`${t.apply} ${sub.symbol}`}
                >
                  {t.apply}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {!loading && substitutions.length > VISIBLE && (
        <button type="button" className="ui-btn ui-btn-quiet" onClick={() => setShowAll(v => !v)} aria-expanded={showAll}>
          {showAll ? t.showFewer : `${t.showAllN} ${substitutions.length}`}
        </button>
      )}
    </section>
  );
}
