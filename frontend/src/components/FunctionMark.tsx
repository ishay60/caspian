import type { HarmonicFunction } from '../lib/chordColor';

interface Props {
  fn: HarmonicFunction;
  size?: number;
  color?: string;
}

/**
 * A shape for each harmonic function, so function is never carried by colour
 * alone. Diatonic is the baseline and has no mark.
 *  - secondary dominant: arrow (it leans toward another chord)
 *  - borrowed: open square (taken from outside the key)
 *  - diminished: small circle (the ° of chord symbols)
 *  - deceptive: wave (the resolution swerves)
 *  - other non-diatonic: dot
 */
export function FunctionMark({ fn, size = 10, color = 'currentColor' }: Props) {
  if (fn === 'diatonic') return null;
  const common = {
    width: size,
    height: size,
    viewBox: '0 0 10 10',
    'aria-hidden': true as const,
    style: { display: 'inline-block', flexShrink: 0, overflow: 'visible' },
  };
  switch (fn) {
    case 'secondary_dominant':
      return (
        <svg {...common}><path d="M1 5h7M5.5 2.2 8.3 5 5.5 7.8" fill="none" stroke={color} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
      );
    case 'borrowed':
      return (
        <svg {...common}><rect x="1.5" y="1.5" width="7" height="7" fill="none" stroke={color} strokeWidth="1.6" /></svg>
      );
    case 'diminished':
      return (
        <svg {...common}><circle cx="5" cy="5" r="3.2" fill="none" stroke={color} strokeWidth="1.6" /></svg>
      );
    case 'deceptive':
      return (
        <svg {...common}><path d="M0.8 6c1.4-2.6 2.8-2.6 4.2 0s2.8 2.6 4.2 0" fill="none" stroke={color} strokeWidth="1.6" strokeLinecap="round" /></svg>
      );
    default:
      return (
        <svg {...common}><circle cx="5" cy="5" r="2" fill={color} /></svg>
      );
  }
}
