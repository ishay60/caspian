/**
 * Run Basic Pitch (the same npm package the app uses) on every WAV in a folder
 * and cache the raw model output, so post-processing can be tuned quickly.
 * Usage: npx tsx scripts/audio-eval/infer.ts /tmp/clips
 */
import { readWav } from './wav';
import { readFileSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { createRequire } from 'node:module';
import * as tf from '@tensorflow/tfjs';
import { BasicPitch } from '@spotify/basic-pitch';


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
