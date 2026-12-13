/**
 * Run Basic Pitch (the same npm package the app uses) on every WAV in a folder
 * and cache the raw model output, so post-processing can be tuned quickly.
 * Usage: npx tsx scripts/audio-eval/infer.ts /tmp/clips
 */
import { readFileSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { createRequire } from 'node:module';
import * as tf from '@tensorflow/tfjs';
import { BasicPitch } from '@spotify/basic-pitch';

function readWav(path: string): Float32Array {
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

async function main(dir: string) {
  const pkg = dirname(createRequire(import.meta.url).resolve('@spotify/basic-pitch/package.json'));
  const json = JSON.parse(readFileSync(join(pkg, 'model/model.json'), 'utf8'));
  const weights = readFileSync(join(pkg, 'model/group1-shard1of1.bin'));
  const model = tf.loadGraphModel(tf.io.fromMemory({
    modelTopology: json.modelTopology, format: json.format, generatedBy: json.generatedBy, convertedBy: json.convertedBy,
    weightSpecs: json.weightsManifest[0].weights, weightData: weights.buffer.slice(weights.byteOffset, weights.byteOffset + weights.byteLength),
    signature: json.signature, userDefinedMetadata: json.userDefinedMetadata,
  }));
  const bp = new BasicPitch(model);
  for (const f of readdirSync(dir).filter(f => f.endsWith('.wav')).sort()) {
    const out = join(dir, f.replace('.wav', '.model.json'));
    if (existsSync(out)) continue;
    const t0 = Date.now();
    const frames: number[][] = [], onsets: number[][] = [], contours: number[][] = [];
    await bp.evaluateModel(readWav(join(dir, f)), (a, b, c) => { frames.push(...a); onsets.push(...b); contours.push(...c); }, () => {});
    writeFileSync(out, JSON.stringify({ frames, onsets, contours }));
    console.log(f, ((Date.now() - t0) / 1000).toFixed(1), 's');
  }
}
main(process.argv[2]);
