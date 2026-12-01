import type { Section } from '../types';
import { getChordFunction, STRIPE_VAR } from '../lib/chordColor';

interface Props {
  sections: Section[];
  orientation?: 'horizontal' | 'vertical';
  activeSection?: number | null;
  onJump?: (sectionIndex: number) => void;
  /** Accessible name for the whole band */
  label: string;
  /** Draw the stripes thin but keep a 24px hit area around them */
  thin?: boolean;
}

/**
 * The song's harmony as a cassette-label stripe band: one stripe per chord,
 * coloured by harmonic function, grouped by section. Each section group is a
 * button that jumps to that section.
 */
export function HarmonyBand({ sections, orientation = 'horizontal', activeSection = null, onJump, label, thin = false }: Props) {
  const vertical = orientation === 'vertical';
  const groups = sections
    .map((s, i) => ({ s, i }))
    .filter(({ s }) => s.chords.length > 0);

  return (
    <nav aria-label={label} className={vertical ? 'h-full' : 'h-full w-full'}>
      <ol
        className={vertical ? 'flex flex-col h-full gap-[3px]' : 'flex h-full w-full gap-[3px]'}
        style={{ listStyle: 'none', margin: 0, padding: 0 }}
        dir="ltr"
      >
        {groups.map(({ s, i }) => {
          const active = activeSection === i;
          return (
            <li key={i} style={{ flex: `${s.chords.length} 1 0` }} className="min-w-0 min-h-0">
              <button
                type="button"
                onClick={() => onJump?.(i)}
                aria-label={`${s.name}: ${s.chords.map(c => c.symbol).join(' ')}`}
                aria-current={active ? 'location' : undefined}
                title={s.name}
                className={`group block w-full h-full cursor-pointer border-0 bg-transparent ${vertical ? '' : 'text-start'}`}
                style={{ padding: thin ? (vertical ? '0 7px' : '8px 0') : 0 }}
              >
                <span
                  className={vertical ? 'flex flex-col h-full w-full' : 'flex h-full w-full'}
                  style={{
                    outline: active ? '2px solid var(--color-on-cover)' : 'none',
                    outlineOffset: 2,
                    opacity: activeSection !== null && !active ? 0.35 : 1,
                    transition: 'opacity 160ms ease',
                  }}
                >
                  {s.chords.map((c, ci) => (
                    <span
                      key={ci}
                      className="block flex-1"
                      style={{
                        backgroundColor: STRIPE_VAR[getChordFunction(c)],
                        boxShadow: vertical
                          ? 'inset 0 -1px 0 color-mix(in srgb, var(--color-cover) 35%, transparent)'
                          : 'inset -1px 0 0 color-mix(in srgb, var(--color-cover) 35%, transparent)',
                      }}
                    />
                  ))}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
