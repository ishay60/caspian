import { useState, useCallback } from 'react';
import { Minus, Plus, RotateCcw } from 'lucide-react';
import { capoFret, keyRootName } from '../lib/transpose';
import { useSettings } from '../lib/settingsContext';

const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'] as const;

interface Props {
  currentKey: { root_name: string; root: number; mode: string };
  onTranspose: (semitones: number) => void;
  /** The capo fret the fetched sheet is written for. */
  sheetCapo?: number;
  /** The capo in use after the smart-capo suggestion was applied (shown instead of the computed one). */
  capoOverride?: number;
  /** Back to the song as it came (key and capo). */
  onReset?: () => void;
}

/** Compact transpose control: half-step down/up, jump to any key, reset, capo hint. */
export function TransposeBar({ currentKey, onTranspose, sheetCapo = 0, capoOverride, onReset }: Props) {
  const { t } = useSettings();
  const [originalRoot] = useState(currentKey.root);

  const currentRoot = ((currentKey.root % 12) + 12) % 12;
  const capo = capoFret(originalRoot, currentRoot);
  const changed = currentRoot !== originalRoot;

  const toPitch = useCallback(
    (targetPitch: number) => {
      const semitones = ((targetPitch - currentRoot) % 12 + 12) % 12;
      if (semitones !== 0) onTranspose(semitones);
    },
    [currentRoot, onTranspose],
  );

  return (
    <div className="flex items-center gap-2 flex-wrap" role="group" aria-label={t.key}>
      <div className="inline-flex items-center rounded-[var(--radius-md)] border" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={{ minHeight: '2.15rem', borderRadius: 'var(--radius-md) 0 0 var(--radius-md)' }}
          onClick={() => onTranspose(-1)}
          aria-label={t.transposeDown}
          title={t.transposeDown}
        >
          <Minus size={15} aria-hidden />
        </button>
        <label className="relative">
          <span className="sr-only">{t.key}</span>
          <select
            value={currentRoot}
            onChange={e => toPitch(Number(e.target.value))}
            className="appearance-none bg-transparent border-0 h-[2.15rem] px-2 text-center font-semibold tabular cursor-pointer"
            style={{ color: 'var(--color-text)', minWidth: '3.25rem', textAlignLast: 'center' }}
          >
            {NOTE_NAMES.map((_, pitch) => (
              <option key={pitch} value={pitch}>{keyRootName(pitch, currentKey.mode)}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={{ minHeight: '2.15rem', borderRadius: '0 var(--radius-md) var(--radius-md) 0' }}
          onClick={() => onTranspose(1)}
          aria-label={t.transposeUp}
          title={t.transposeUp}
        >
          <Plus size={15} aria-hidden />
        </button>
      </div>
      {changed && (
        <button
          type="button"
          className="ui-btn ui-btn-quiet"
          onClick={() => (onReset ? onReset() : toPitch(originalRoot))}
          title={`${t.reset} (${keyRootName(originalRoot, currentKey.mode)})`}
        >
          <RotateCcw size={14} aria-hidden />
          {t.reset}
        </button>
      )}
      <span className="text-sm tabular" style={{ color: 'var(--color-neutral)' }}>
        {capoOverride !== undefined
          ? (capoOverride > 0 ? `${t.capoFret} ${capoOverride}` : t.noCap)
          : changed
          ? (capo > 0 ? `${t.capoFret} ${capo}` : t.noCap)
          : (sheetCapo > 0 ? `${t.capoFret} ${sheetCapo}` : t.noCap)}
      </span>
    </div>
  );
}
