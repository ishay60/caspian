import type { Section } from '../types';
import { useSettings } from '../lib/settingsContext';
import { CIRCLE, circlePosition } from '../lib/circleOfFifths';

const SIZE = 168;
const R = 62;
const C0 = SIZE / 2;

function point(step: number, r = R): [number, number] {
  const a = (step / 12) * 2 * Math.PI - Math.PI / 2;
  return [C0 + r * Math.cos(a), C0 + r * Math.sin(a)];
}

/** The keys a section moves through, on the circle of fifths; a major-third cycle draws its triangle. */
export function CircleOfFifths({ roots, cycleRoots = [], label }: {
  roots: number[];
  cycleRoots?: number[];
  label: string;
}) {
  const lit = new Set(roots.map(circlePosition));
  const tri = [...new Set(cycleRoots.map(circlePosition))].sort((a, b) => a - b);
  return (
    <svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={label} data-testid="circle-of-fifths">
      <circle cx={C0} cy={C0} r={R} fill="none" stroke="var(--color-border)" />
      {tri.length === 3 && (
        <polygon
          points={tri.map(s => point(s, R).join(',')).join(' ')}
          fill="color-mix(in srgb, var(--color-accent) 10%, transparent)"
          stroke="var(--color-accent)"
          strokeWidth={1.5}
          data-testid="key-triangle"
        />
      )}
      {CIRCLE.map((name, step) => {
        const [x, y] = point(step);
        const on = lit.has(step);
        return (
          <g key={name}>
            <circle cx={x} cy={y} r={on ? 12 : 10} fill={on ? 'var(--color-accent)' : 'var(--color-surface)'} stroke="var(--color-border)" />
            <text
              x={x} y={y} textAnchor="middle" dominantBaseline="central"
              fontSize={on ? 11 : 10} fontWeight={on ? 600 : 400}
              fill={on ? 'var(--color-on-accent)' : 'var(--color-text-secondary)'}
            >{name}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** "Keys in this section: B → G → Eb ...", the cycle if there is one, and the circle. */
export function SectionKeyAreas({ section }: { section: Section }) {
  const { t } = useSettings();
  const areas = section.key_areas ?? [];
  if (areas.length === 0) return null;
  const cycle = section.key_cycle;
  const roots = [...new Set(areas.map(a => a.key.root))];
  // A major-third cycle: the start key and the keys 4 and 8 semitones above it.
  const cycleRoots = cycle ? [0, 4, 8].map(i => (cycle.start_root + i) % 12) : [];
  return (
    <div className="flex flex-wrap items-center gap-4 mt-2" data-testid="key-areas">
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-sm">
          <span className="font-semibold">{cycle ? t.keyCycle : t.keyAreas}: </span>
          <span dir="ltr">{(cycle ? cycle.keys : areas.map(a => a.key.root_name)).join(' → ')}</span>
        </p>
        {cycle && (
          <p className="text-sm" dir="ltr" style={{ color: 'var(--color-text-secondary)' }}>
            {areas.map(a => a.key.root_name).join(' ')}
          </p>
        )}
        <p className="text-xs" style={{ color: 'var(--color-neutral)' }}>
          {cycle ? t.keyCycleDef
            : areas.every(a => a.approach === 'none') ? t.keyChangesDef : t.keyAreasDef}
        </p>
      </div>
      <CircleOfFifths roots={roots} cycleRoots={cycleRoots} label={t.circleOfFifths} />
    </div>
  );
}
