# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Musicians (guitarists, pianists, songwriters) who want to understand why the chords of a song work. They are mostly studying Israeli/Hebrew repertoire, usually with an instrument in hand, on a laptop or a phone propped on a music stand. Their job: get a song's chords in, then read what each chord is doing and try alternatives.

## Product Purpose

Caspian turns a chord sheet into a harmonic analysis: detected key and mode, roman numerals, secondary dominants, borrowed (modal-interchange) chords, diminished-chord interpretations, deceptive resolutions, bass-line motion and recurring patterns. Success is a musician reading a song's harmony at a glance and coming away able to explain, play and vary it.

## Positioning

An analysis tool built around Hebrew songs: it parses the formats Israeli chord sites and songbooks actually use (including `chords | lyrics` lines and right-to-left lyrics), and explains chords in functional-harmony terms rather than only showing fingerings.

## Operating Context

- Input by pasting a chord sheet (Format A `chords | lyrics`, chords-over-lyrics, ChordPro, bar notation, website paste), by a lyrics-first editor, by searching Ultimate Guitar / Tab4u, or by scanning a photo of a sheet.
- Output read while playing: transpose, capo hint, staff / piano / guitar views, fretboard explorer, chord playback and practice mode, tuner.
- Songs saved to a local library; optional account; optional LLM narrative, free on Groq (a few a day per visitor) or with the user's own Anthropic or OpenAI key.

## Capabilities and Constraints

- React 19 + Vite + Tailwind v4 frontend; FastAPI backend (`src/caspian`).
- Interface language: English by default, Hebrew available (RTL). Song content is usually Hebrew, so every song surface must render RTL text correctly inside an LTR interface.
- Chord-over-lyrics display depends on column alignment, so that block needs a monospace face.
- Terminology: section, bar, chord, roman numeral, key, mode, transpose, capo, substitution.

## Evidence on Hand

- Sample song in the app: "יום שישי חזר" (Matti Caspi), plus `examples/`.
- No testimonials, user counts, pricing or press exist; none may be invented.

## Product Principles

1. The song is the subject: analysis is shown on the song itself, not in a separate report.
2. Every marking must be explainable in plain functional-harmony terms.
3. Hebrew content is first-class, even when the interface is English.
4. Usable mid-practice: readable at arm's length, quick to transpose and replay.

## Accessibility & Inclusion

Harmonic function is encoded by colour, so it must never be colour alone: chord function also needs a text or shape cue somewhere reachable (legend, inspector label). Text contrast to WCAG AA in every theme.
