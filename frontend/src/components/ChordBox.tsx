/** A guitar chord box: six strings, five frets, dots where the fingers go. */

import type { ReactElement } from 'react';
import { GUITAR_STANDARD_TUNING } from '../lib/musicTheory';
import type { Frets } from '../lib/chordShapes';

function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback;
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
}

export function ChordBox({ frets, rootPc, color, barre, scale = 1, label }: {
  frets: Frets;
  /** Pitch class of the root, marked "R". */
  rootPc: number;
  color: string;
  barre?: { fret: number; from: number; to: number };
  scale?: number;
  /** Accessible name, e.g. "Am: x 0 2 2 1 0". */
  label?: string;
}) {
  const held = frets.filter((f): f is number => f !== null && f > 0);
  const minFret = held.length ? Math.min(...held) : 1;
  const maxFret = held.length ? Math.max(...held) : 1;
  const shown = 5;
  let startFret = 1;
  if (maxFret > shown) startFret = Math.max(1, maxFret - shown + 1, minFret);

  const staffLine = cssVar('--color-staff-line', '#475569');
  const neutral = cssVar('--color-neutral', '#94a3b8');
  const bg = cssVar('--color-bg', '#0f172a');
  const text = cssVar('--color-text', '#e2e8f0');

  const sx = 16, fy = 20, left = 30, top = 24;
  const width = left + 5 * sx + 20;
  const height = top + shown * fy + 8;
  const out: ReactElement[] = [];

  for (let s = 0; s < 6; s++) {
    out.push(<line key={`s${s}`} x1={left + s * sx} y1={top} x2={left + s * sx} y2={top + shown * fy} stroke={staffLine} strokeWidth={1} />);
  }
  for (let f = 0; f <= shown; f++) {
    const nut = f === 0 && startFret === 1;
    out.push(<line key={`f${f}`} x1={left} y1={top + f * fy} x2={left + 5 * sx} y2={top + f * fy} stroke={nut ? neutral : staffLine} strokeWidth={nut ? 3 : 1} />);
  }
  if (startFret > 1) {
    out.push(<text key="pos" x={left - 14} y={top + fy / 2 + 4} textAnchor="middle" fill={neutral} fontSize="10" fontFamily="JetBrains Mono, ui-monospace, monospace">{startFret}</text>);
  }
  if (barre && barre.fret >= startFret) {
    const y = top + (barre.fret - startFret + 0.5) * fy;
    out.push(<rect key="barre" x={left + barre.from * sx - 6} y={y - 6} width={(barre.to - barre.from) * sx + 12} height={12} rx={6} fill={color} opacity={0.85} />);
  }
  for (let s = 0; s < 6; s++) {
    const x = left + s * sx;
    const fret = frets[s];
    if (fret === null) {
      out.push(<text key={`m${s}`} x={x} y={top - 8} textAnchor="middle" fill={staffLine} fontSize="11" fontWeight="bold" fontFamily="Rubik, system-ui, sans-serif">x</text>);
      continue;
    }
    const isRoot = (GUITAR_STANDARD_TUNING[s] + fret) % 12 === rootPc;
    if (fret === 0) {
      out.push(<circle key={`o${s}`} cx={x} cy={top - 8} r={5} fill={isRoot ? color : 'none'} stroke={color} strokeWidth={1.5} />);
      if (isRoot) out.push(<text key={`or${s}`} x={x} y={top - 4.5} textAnchor="middle" fill={bg} fontSize="7" fontWeight="bold" fontFamily="Rubik, system-ui, sans-serif">R</text>);
      continue;
    }
    const y = top + (fret - startFret + 0.5) * fy;
    out.push(<circle key={`c${s}`} cx={x} cy={y} r={6} fill={color} stroke={isRoot ? text : color} strokeWidth={isRoot ? 2 : 0} />);
    if (isRoot) out.push(<text key={`cr${s}`} x={x} y={y + 3.5} textAnchor="middle" fill={bg} fontSize="8" fontWeight="bold" fontFamily="Rubik, system-ui, sans-serif">R</text>);
  }

  return (
    <svg
      width={width * scale} height={height * scale} viewBox={`0 0 ${width} ${height}`} className="block"
      role="img" aria-label={label ?? frets.map(f => (f === null ? 'x' : f)).join(' ')}
      data-frets={frets.map(f => (f === null ? 'x' : f)).join(',')}
    >
      {out}
    </svg>
  );
}
