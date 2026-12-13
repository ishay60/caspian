import { readFileSync } from 'node:fs';

/** A 16-bit PCM WAV as mono samples in -1..1. */
export function readWav(path: string): Float32Array {
  const b = readFileSync(path);
  let o = 12;
  let fmt = { ch: 1, rate: 0, bits: 16 };
  while (o < b.length) {
    const id = b.toString('ascii', o, o + 4), size = b.readUInt32LE(o + 4);
    if (id === 'fmt ') fmt = { ch: b.readUInt16LE(o + 10), rate: b.readUInt32LE(o + 12), bits: b.readUInt16LE(o + 22) };
    if (id === 'data') {
      if (fmt.rate !== 22050 || fmt.bits !== 16) throw new Error(`${path}: need 22050 Hz 16-bit, got ${fmt.rate}/${fmt.bits}`);
      const n = size / 2 / fmt.ch, out = new Float32Array(n);
      for (let i = 0; i < n; i++) { let s = 0; for (let c = 0; c < fmt.ch; c++) s += b.readInt16LE(o + 8 + (i * fmt.ch + c) * 2); out[i] = s / fmt.ch / 32768; }
      return out;
    }
    o += 8 + size + (size % 2);
  }
  throw new Error('no data chunk');
}
