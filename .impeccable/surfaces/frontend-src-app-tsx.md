---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: ["frontend/src/components/AnalysisView.tsx"]
---

# Surface: Caspian app (analysis workbench)

Mode: operate. Code-led (operate surface; no image generation available).
Audience and job: musicians studying a Hebrew song's harmony, instrument in hand, laptop or phone on a stand, evening lamp light. Task: get chords in, read what each chord does, transpose, try substitutions.
Constraints: English UI by default with Hebrew RTL song content; chord-over-lyrics needs monospace; function colour never the only cue.

## Direction contract

THESIS: The song is a cassette in your hand: its cover tells you the title and key, its stripe band shows the whole harmony at once. Refuses the category default of stacked identical cards per section.

OWN-WORLD: Tape-oxide brown field (#2B1A14) owns the top of every page; cool label-stock ground below. Five function colours are the only hues, printed as stripes. Karantina condensed for titles and spine, Rubik for UI, tabular figures for the tracklist, mono only for the lead sheet. Small radii, no shadows except popovers.

STORY: Visitor pastes or picks a song, sees its key and harmonic character on the cover, scans the tracklist for where the interesting chords are, jumps there, selects a chord, reads its function and substitutions, transposes and plays.

FIRST VIEWPORT: Oxide band: nav row, then Hebrew title at display scale, artist, key, the full-width stripe band. Below: tracklist table left, chord inspector right; sections follow.

FORM: Cassette J-card (inlay), my list position 5 of 7, seed: 91acae2d3b030d66. Signature move: the stripe band repeats as a sticky vertical spine minimap; click a section to jump, current section marked.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Unresolved
- Roll ran degraded (no challengers, service unreachable from this environment).
