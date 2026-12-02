/**
 * YIN pitch detection (de Cheveigné & Kawahara, 2002).
 *
 * Takes the FIRST lag whose normalised difference dips below the threshold,
 * which is what keeps it from locking onto 2x/3x the period (octave/fifth
 * errors) the way "highest autocorrelation peak" does.
 * Returns the fundamental in Hz, or null when there's no clear pitch.
 */
export function detectPitch(
  buf: Float32Array,
  sampleRate: number,
  minHz = 50,
  maxHz = 1200,
  threshold = 0.15,
): number | null {
  let rms = 0;
  for (let i = 0; i < buf.length; i++) rms += buf[i] * buf[i];
  if (Math.sqrt(rms / buf.length) < 0.01) return null; // too quiet

  const W = Math.floor(buf.length / 2);
  const tauMin = Math.floor(sampleRate / maxHz);
  const tauMax = Math.min(W - 2, Math.ceil(sampleRate / minHz));
  const d = new Float32Array(tauMax + 2);

  // Difference function, turned into the cumulative mean normalised difference.
  let running = 0;
  d[0] = 1;
  for (let tau = 1; tau <= tauMax + 1; tau++) {
    let s = 0;
    for (let i = 0; i < W; i++) {
      const x = buf[i] - buf[i + tau];
      s += x * x;
    }
    running += s;
    d[tau] = running > 0 ? (s * tau) / running : 1;
  }

  for (let tau = tauMin; tau <= tauMax; tau++) {
    if (d[tau] < threshold) {
      while (tau + 1 <= tauMax && d[tau + 1] < d[tau]) tau++; // bottom of the dip
      const a = d[tau - 1], b = d[tau], c = d[tau + 1];
      const denom = a - 2 * b + c;
      // Clamp: at the edge of the search range the dip may not be a true
      // minimum, and an unbounded shift can even make the lag negative.
      const shift = denom !== 0 ? Math.max(-0.5, Math.min(0.5, (a - c) / (2 * denom))) : 0;
      const hz = sampleRate / (tau + shift);
      return hz >= minHz && hz <= maxHz ? hz : null;
    }
  }
  return null;
}
