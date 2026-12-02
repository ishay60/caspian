import { describe, it, expect } from 'vitest';
import { detectPitch } from './pitch';

const SR = 48000;
const N = 4096;

/** Seeded PRNG (mulberry32) so the noise is random-like but reproducible. */
function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A plucked-string-like tone: fundamental plus harmonics, a little noise. */
function tone(f: number, harmonics: number[]): Float32Array {
  const b = new Float32Array(N);
  const rand = rng(Math.round(f * 100));
  for (let i = 0; i < N; i++) {
    let s = 0;
    harmonics.forEach((a, k) => (s += a * Math.sin((2 * Math.PI * f * (k + 1) * i) / SR + k)));
    b[i] = 0.3 * s + 0.02 * (rand() * 2 - 1); // noise, ±0.02
  }
  return b;
}

const cents = (got: number, want: number) => 1200 * Math.log2(got / want);
const STRINGS = [82.41, 110, 146.83, 196, 246.94, 329.63];
const TIMBRES = { pure: [1], guitar: [1, 0.8, 0.5, 0.3, 0.2], strongSecond: [0.4, 1, 0.6, 0.3] };

describe('detectPitch (YIN)', () => {
  for (const [name, h] of Object.entries(TIMBRES)) {
    it(`reads every guitar string within 3 cents, ${name} timbre, in tune and ±10 cents`, () => {
      for (const f0 of STRINGS) {
        for (const off of [-10, 0, 10]) {
          const f = f0 * 2 ** (off / 1200);
          const got = detectPitch(tone(f, h), SR);
          expect(got, `${f.toFixed(2)} Hz`).not.toBeNull();
          expect(Math.abs(cents(got!, f)), `${f.toFixed(2)} Hz -> ${got}`).toBeLessThan(3);
        }
      }
    });
  }

  it('reads A1 (55 Hz) for bass and drop tunings', () => {
    const got = detectPitch(tone(55, TIMBRES.guitar), SR);
    expect(Math.abs(cents(got!, 55))).toBeLessThan(3);
  });

  it('never returns a value outside the range', () => {
    for (const f of [1210, 1300, 2400, 3000]) {
      const got = detectPitch(tone(f, [1]), SR);
      if (got !== null) expect(got, `${f} Hz -> ${got}`).toBeLessThanOrEqual(1200);
    }
  });

  it('returns null for loud noise', () => {
    const rand = rng(7);
    const b = new Float32Array(N).map(() => 0.3 * (rand() * 2 - 1));
    expect(detectPitch(b, SR)).toBeNull();
  });

  it('returns null for silence', () => {
    expect(detectPitch(new Float32Array(N), SR)).toBeNull();
  });
});
