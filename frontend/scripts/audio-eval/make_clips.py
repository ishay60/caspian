"""Make the audio test set for "Notes from a recording".

Public-domain melodies, written out here by hand (no copied recordings or
transcriptions), rendered with alphaTab's own SONiVOX soundfont through
FluidSynth, then some get noise and a simple reverb. Each clip comes with a
JSON file of the true notes (onset seconds, MIDI pitch, beats).

Usage: python make_clips.py OUT_DIR [heldout|legato]  (needs fluidsynth, mido, numpy, scipy, soundfile)
"heldout" makes a second set for checking tuned settings: other tempos,
instruments, keys (+2 semitones) and louder noise (15 dB).
"""
import json, subprocess, sys
from pathlib import Path

import mido
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

SF2 = Path(__file__).resolve().parents[2] / "node_modules/@coderline/alphatab/dist/soundfont/sonivox.sf2"
SR = 22050
C4, D4, E4, F4, G4, A4, B4 = 60, 62, 64, 65, 67, 69, 71
C5, D5, E5, F5, G5 = 72, 74, 76, 77, 79

# (pitch, beats); pitch None = rest. All tunes are traditional / public domain.
MELODIES = {
    "ode_to_joy": [(E4,1),(E4,1),(F4,1),(G4,1),(G4,1),(F4,1),(E4,1),(D4,1),(C4,1),(C4,1),(D4,1),(E4,1),(E4,1.5),(D4,.5),(D4,2)],
    "twinkle": [(C4,1),(C4,1),(G4,1),(G4,1),(A4,1),(A4,1),(G4,2),(F4,1),(F4,1),(E4,1),(E4,1),(D4,1),(D4,1),(C4,2)],
    "frere_jacques": [(C4,1),(D4,1),(E4,1),(C4,1)]*2 + [(E4,1),(F4,1),(G4,2)]*2 + [(G4,.5),(A4,.5),(G4,.5),(F4,.5),(E4,1),(C4,1)]*2 + [(C4,1),(55,1),(C4,2)]*2,
    "mary_lamb": [(E4,1),(D4,1),(C4,1),(D4,1),(E4,1),(E4,1),(E4,2),(D4,1),(D4,1),(D4,2),(E4,1),(G4,1),(G4,2),(E4,1),(D4,1),(C4,1),(D4,1),(E4,1),(E4,1),(E4,1),(E4,1),(D4,1),(D4,1),(E4,1),(D4,1),(C4,4)],
    "jingle_bells": [(E4,1),(E4,1),(E4,2),(E4,1),(E4,1),(E4,2),(E4,1),(G4,1),(C4,1.5),(D4,.5),(E4,4)],
    "greensleeves": [(A4,1),(C5,2),(D5,1),(E5,1.5),(F5,.5),(E5,1),(D5,2),(B4,1),(G4,1.5),(A4,.5),(B4,1),(C5,2),(A4,1),(A4,1.5),(68,.5),(A4,1),(B4,2),(68,1),(E4,2)],
    "korobeiniki": [(E5,1),(B4,.5),(C5,.5),(D5,1),(C5,.5),(B4,.5),(A4,1),(A4,.5),(C5,.5),(E5,1),(D5,.5),(C5,.5),(B4,1.5),(C5,.5),(D5,1),(E5,1),(C5,1),(A4,1),(A4,2)],
    "amazing_grace": [(D4,1),(G4,2),(B4,.5),(G4,.5),(B4,2),(A4,1),(G4,2),(E4,1),(D4,2),(D4,1),(G4,2),(B4,.5),(G4,.5),(B4,2),(A4,1),(D5,3)],
    "saints": [(C4,1),(E4,1),(F4,1),(G4,4),(None,1),(C4,1),(E4,1),(F4,1),(G4,4),(None,1),(C4,1),(E4,1),(F4,1),(G4,2),(E4,2),(C4,2),(E4,2),(D4,4)],
    "fur_elise": [(E5,.5),(75,.5),(E5,.5),(75,.5),(E5,.5),(B4,.5),(D5,.5),(C5,.5),(A4,1.5),(C4,.5),(E4,.5),(A4,.5),(B4,1.5),(E4,.5),(68,.5),(B4,.5),(C5,1.5)],
}
# Chords (root position triads, one per bar of 4 beats) under some melodies.
CHORDS = {
    "ode_to_joy": [[48,52,55],[43,47,50],[48,52,55],[43,47,50]],
    "twinkle": [[48,52,55],[53,57,60],[48,52,55],[43,47,50]],
    "saints": [[48,52,55]]*5 + [[43,47,50]]*2,
    "amazing_grace": [[43,47,50],[48,52,55],[43,47,50],[50,54,57]],
}
PROGRAMS = {"guitar": 24, "piano": 0, "flute": 73}


def write_midi(path, melody, bpm, program, transpose, chords, gate=0.92):
    mid = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    tr.append(mido.Message("program_change", program=program, channel=0))
    events, truth, beat = [], [], 0.0
    for p, b in melody:
        if p is not None:
            q = p + transpose
            events += [(beat, "on", 0, q, 100), (beat + b * gate, "off", 0, q, 0)]
            truth.append({"onset": beat * 60 / bpm, "pitch": q, "beat": beat, "beats": b, "part": "melody"})
        beat += b
    if chords:
        tr.append(mido.Message("program_change", program=0, channel=1))
        for i, ch in enumerate(chords):
            for q in ch:
                events += [(i * 4, "on", 1, q, 60), (i * 4 + 3.9, "off", 1, q, 0)]
                truth.append({"onset": i * 4 * 60 / bpm, "pitch": q, "beat": i * 4, "beats": 4, "part": "chord"})
    events.sort(key=lambda e: (e[0], e[1] == "on"))
    now = 0
    for t, kind, chn, q, vel in events:
        tick = round(t * 480)
        tr.append(mido.Message("note_on" if kind == "on" else "note_off", note=q, velocity=vel, channel=chn, time=tick - now))
        now = tick
    mid.save(path)
    return sorted(truth, key=lambda n: (n["onset"], n["pitch"]))


def degrade(y, seed, snr_db=20, reverb_s=0.5):  # noqa: D401
    rng = np.random.default_rng(seed)
    n = int(SR * reverb_s)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * reverb_s / 6))
    ir[0] = 1.0
    wet = fftconvolve(y, ir * 0.08)[: len(y)]
    y = y + wet
    noise = rng.standard_normal(len(y))
    noise *= np.sqrt(np.mean(y ** 2) / np.mean(noise ** 2) / 10 ** (snr_db / 10))
    y = y + noise
    return y / (np.abs(y).max() + 1e-9) * 0.9


def sine_clip(melody, bpm, transpose, seed):
    """A plain tone with a slow (80 ms) swell and almost no gap between notes: the hardest case for
    repeated notes, as in the live test (13 Dec 2026)."""
    rng = np.random.default_rng(seed)
    beat_s = 60 / bpm
    total = sum(b for _, b in melody) * beat_s + 1
    y = np.zeros(int(total * SR) + 1)
    truth, t = [], 0.3
    for p, b in melody:
        if p is not None:
            q = p + transpose
            f = 440 * 2 ** ((q - 69) / 12)
            n = int(b * beat_s * 0.97 * SR)
            x = np.arange(n) / SR
            env = np.minimum(1, x / 0.08) * np.minimum(1, (n / SR - x) / 0.02)
            s0 = int(t * SR)
            y[s0:s0 + n] += 0.4 * env * (np.sin(2 * np.pi * f * x) + 0.2 * np.sin(4 * np.pi * f * x))
            truth.append({"onset": t, "pitch": q, "beat": (t - 0.3) / beat_s, "beats": b, "part": "melody"})
        t += b * beat_s
    y += rng.standard_normal(len(y)) * 0.003
    return y / np.abs(y).max() * 0.9, truth


def legato(out):
    """Repeated notes played smoothly: flute and piano with the next note starting as the last one ends,
    and plain swelling tones."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    names = ["twinkle", "jingle_bells", "mary_lamb", "ode_to_joy", "saints", "frere_jacques"]
    for i, name in enumerate(names):
        bpm = [92, 112, 100, 84, 120, 104][i]
        inst = "flute" if i % 2 == 0 else "piano"
        clip = f"{name}_{inst}_legato"
        truth = write_midi(out / f"{clip}.mid", MELODIES[name], bpm, PROGRAMS[inst], 0, None, gate=1.0)
        wav = out / f"{clip}.wav"
        subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-r", str(SR), "-F", str(wav), str(SF2), str(out / f"{clip}.mid")], check=True, capture_output=True)
        y, _ = sf.read(wav)
        if y.ndim > 1: y = y.mean(axis=1)
        if i >= 3: y = degrade(y, seed=i, snr_db=20)
        sf.write(wav, y.astype(np.float32), SR, subtype="PCM_16")
        (out / f"{clip}.json").write_text(json.dumps({"bpm": bpm, "instrument": inst, "noisy": i >= 3, "chords": False, "notes": truth}))
    for i, name in enumerate(["twinkle", "jingle_bells", "mary_lamb", "ode_to_joy"]):
        bpm = [100, 120, 90, 110][i]
        y, truth = sine_clip(MELODIES[name], bpm, 0, i)
        clip = f"{name}_tone_legato"
        sf.write(out / f"{clip}.wav", y.astype(np.float32), SR, subtype="PCM_16")
        (out / f"{clip}.json").write_text(json.dumps({"bpm": bpm, "instrument": "tone", "noisy": False, "chords": False, "notes": truth}))
    print("legato clips in", out)


def main(out, heldout=False):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    plan = []
    insts = ["piano", "flute", "guitar"] if heldout else ["guitar", "piano", "flute"]
    key = 2 if heldout else 0
    tempos = [72, 100, 140, 88, 116] if heldout else [96, 120, 84, 132, 108]
    snr = 15 if heldout else 20
    for i, (name, mel) in enumerate(MELODIES.items()):
        inst = insts[i % 3]
        transpose = key + (-12 if inst == "guitar" and name in ("korobeiniki", "greensleeves", "fur_elise") else 0)
        bpm = tempos[i % 5]
        plan.append((f"{name}_{inst}_clean", mel, bpm, inst, transpose, None, False))
        plan.append((f"{name}_{insts[(i + 1) % 3]}_noisy", mel, bpm + 8, insts[(i + 1) % 3], transpose, None, True))
    for name, ch in CHORDS.items():
        plan.append((f"{name}_piano_chords", MELODIES[name], 90 if heldout else 100, "guitar" if heldout else "piano", 12, ch, name in ("saints", "amazing_grace")))
    for clip, mel, bpm, inst, tr, ch, noisy in plan:
        mid = out / f"{clip}.mid"
        truth = write_midi(mid, mel, bpm, PROGRAMS[inst], tr, ch)
        wav = out / f"{clip}.wav"
        subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-r", str(SR), "-F", str(wav), str(SF2), str(mid)], check=True, capture_output=True)
        y, sr = sf.read(wav)
        if y.ndim > 1: y = y.mean(axis=1)
        if noisy: y = degrade(y, seed=len(clip) + (7 if heldout else 0), snr_db=snr)
        sf.write(wav, y.astype(np.float32), SR, subtype="PCM_16")
        (out / f"{clip}.json").write_text(json.dumps({"bpm": bpm, "instrument": inst, "noisy": noisy, "chords": bool(ch), "notes": truth}))
    print(len(plan), "clips in", out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "legato":
        legato(sys.argv[1])
    else:
        main(sys.argv[1], heldout=len(sys.argv) > 2 and sys.argv[2] == "heldout")
