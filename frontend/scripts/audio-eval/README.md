# Scoring "Notes from a recording"

A test set made without copyrighted audio: public-domain tunes written out by hand in
`make_clips.py`, played through alphaTab's own SoundFont (`sonivox.sf2`) with FluidSynth
on guitar, piano and flute, some with reverb and noise, some with chords under the melody.

    python make_clips.py /tmp/clips            # tuning set (24 clips)
    python make_clips.py /tmp/clips2 heldout   # held-out set: other keys, tempos, instruments
    npx tsx scripts/audio-eval/infer.ts /tmp/clips    # Basic Pitch in Node, cached per clip
    npx tsx scripts/audio-eval/eval.ts /tmp/clips best    # or: current (PR 151), pr167 (no attack backtracking)

`make_clips.py` needs FluidSynth, numpy, scipy, mido and soundfile. Notes are matched the
mir_eval way (same pitch, start within 50 ms): https://github.com/mir-evaluation/mir_eval/blob/main/mir_eval/transcription.py (onset_tolerance 0.05)

To see what the app makes of any clip (notes, tempo and the tab), convert it to 22,050 Hz mono WAV
(`ffmpeg -i clip.m4a -ar 22050 -ac 1 clip.wav`), run `infer.ts` on its folder, then:

    npx tsx scripts/audio-eval/show.ts /tmp/real best

13 Dec 2026, eight rendered guitar riffs (One, Blitzkrieg, Back In Black, Come Together): faint blips
far above the riff and a low rumble moved One's whole tab an octave up, and Back In Black came out at
180 bpm. Fixed by `dropFaint`, the stray-proof `octaveShift`, power-chord shapes and the 150 bpm cap.
