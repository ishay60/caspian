import type { BassNote, ChromaticRun } from '../types';
import { useSettings } from '../lib/settingsContext';

interface Props {
  bassLine: BassNote[];
  chromaticRuns: ChromaticRun[];
}

export function BassLine({ bassLine, chromaticRuns }: Props) {
  const { t } = useSettings();
  // Build a set of positions that are part of chromatic runs
  const chromaticPositions = new Set<number>();
  for (const run of chromaticRuns) {
    for (let i = 0; i < run.length; i++) {
      chromaticPositions.add(run.start_position + i);
    }
  }

  return (
    <section aria-label={t.bassLine}>
      <h4 className="text-sm font-semibold mb-1.5">{t.bassLine}</h4>
      <p className="flex flex-wrap items-baseline gap-x-1.5 gap-y-1 text-[0.9375rem]" dir="ltr">
        {bassLine.map((note, i) => {
          const isChromatic = chromaticPositions.has(note.position);
          return (
            <span key={i} className="inline-flex items-baseline gap-1.5">
              {i > 0 && (
                <span aria-hidden className="text-xs" style={{ color: 'var(--color-staff-line)' }}>
                  {getMotionArrow(note.motion_from_previous)}
                </span>
              )}
              <span
                className={isChromatic ? 'font-semibold' : ''}
                style={isChromatic
                  ? { textDecoration: 'underline', textDecorationThickness: '2px', textUnderlineOffset: '4px' }
                  : { color: 'var(--color-text-secondary)' }}
                title={isChromatic ? t.chromaticMotion : undefined}
              >
                {note.name}
              </span>
            </span>
          );
        })}
      </p>
    </section>
  );
}

function getMotionArrow(motion: string | null): string {
  if (!motion) return '\u2192';
  if (motion.includes('chromatic_asc')) return '\u2197';
  if (motion.includes('chromatic_desc')) return '\u2198';
  if (motion.includes('step_asc')) return '\u2191';
  if (motion.includes('step_desc')) return '\u2193';
  if (motion.includes('leap_asc')) return '\u2934';
  if (motion.includes('leap_desc')) return '\u2935';
  if (motion === 'static') return '=';
  return '\u2192';
}
