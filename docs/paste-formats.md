# What a copy from each chord site gives you

A knowledge base of what lands in Caspian's paste box when someone selects a
chord sheet on a website and copies it, and how Caspian reads each one.

## How this was checked (2026-12-10)

Every site below was opened in a real browser (the Claude desktop app's
built-in browser, Chromium) on a live song page. On each page the song's
container was selected with the Selection API (`Range.selectNodeContents`)
and read two ways:

- **Plain text**: `Selection.toString()`, which is what a paste into a
  `<textarea>` receives (`text/plain`).
- **HTML**: the selected range cloned (`Range.cloneContents()`), which shows
  the elements and class names that the copied `text/html` carries.

A real Ctrl+C / Cmd+C could not be sent from the automation (the page
never received the clipboard), so these are the browser's own serializers,
not a clipboard capture. Two known gaps, marked *inferred* below:

- Chrome's real copy may turn no-break spaces (U+00A0) into ordinary spaces;
  `toString()` keeps them. Caspian handles both.
- Chrome's copied HTML adds inline styles. The earlier Nagnu work checked
  that the copied HTML keeps `class` and `data-*` attributes; that was not
  re-checked for every site here.

Pages used (Amazing Grace is in the public domain, so its English fixtures
are verbatim; the Hebrew fixtures keep each site's layout with made-up words):

| Site | Page checked |
| --- | --- |
| Tab4u | https://www.tab4u.com/tabs/songs/1137_%D7%90%D7%A8%D7%99%D7%A7_%D7%90%D7%99%D7%99%D7%A0%D7%A9%D7%98%D7%99%D7%99%D7%9F_-_%D7%A2%D7%98%D7%95%D7%A8_%D7%9E%D7%A6%D7%97%D7%9A.html (song 1137, Love Boy) |
| Negina | https://negina.co.il/chords/איתי-לוי/06 |
| Nagnu | see the "Fix Hebrew chord paste from Nagnu" work (`nagnuPaste.ts`) |
| Ultimate Guitar | https://tabs.ultimate-guitar.com/tab/misc-praise-songs/amazing-grace-chords-66733 |
| Cifra Club | https://www.cifraclub.com.br/john-newton/amazing-grace/ |
| AZChords | https://www.azchords.com/j/judycollins-tabs-48482/amazinggrace-tabs-726173.html |
| Chordie | https://www.chordie.com/chord.pere/www.azchords.com/j/judycollins-tabs-48482/amazinggrace-tabs-726173.html |
| Songsterr | https://www.songsterr.com/a/wsa/john-newton-amazing-grace-chords-s39741 |
| Chordify | https://chordify.net/chords/judy-collins-songs/amazing-grace-chords |
| E-Chords | https://www.e-chords.com/chords/hymns/amazing-grace (not reached, see below) |

Fixtures: `tests/fixtures/paste/`. Tests: `tests/test_parsing/test_site_pastes.py`
(backend) and `frontend/src/lib/chordHtmlPaste.test.ts` (copied HTML).

## The shapes

There are four basic shapes. Every site is one of them plus its own noise.

1. **Chords over lyrics**: a chord row, padded with spaces, over each lyric
   line. Ultimate Guitar, Cifra Club, AZChords, Tab4u.
2. **One box per line**: the site draws each chord with the words under it
   as a box, and plain text puts each box on its own line. Nagnu, Negina
   (Hebrew); Songsterr, Chordie (English).
3. **Inline chords** (ChordPro): `[Am]words`. What Caspian turns shape 2
   into; Chordie keeps its sheets in ChordPro (`<pre class="chordpro">`).
4. **Chords only**: Chordify's chord list, one chord per line.

## Per site

### Tab4u (Hebrew, shape 1)

- Plain text: chord rows over Hebrew rows; a blank line ends each block.
- Every space is a no-break space (678 of them on the checked page).
- The "play tab" button text is glued to the intro label: `פתיחה:נגן טאב`.
- Guitar tab staves sit between chord rows: `e||-----|`, `B|-7-7--|x2||`.
  These made the whole paste look like bar notation (`| ... |`) and parse
  to nothing.
- Labels: `פזמון:`, `סיום:`; most verses have no label, a new block is a new part.
- Parts only named, not written out again: `פזמון x2`, `מעבר כמו הפתיחה`.
- A repeat mark alone under a line: `x4`; inside a chord row: `F#m F#m A F#m x2`.
- HTML: `<table>`s with `td.chords` / `td.song` / `td.tabs`, chord `span.c_C`.

Caspian: `paste_cleanup.py` drops the staves, the button text and the
no-break spaces; `hebrew_chord_rows.py` groups blocks the way a fetched
Tab4u page is grouped (same `_parse_blocks`, same converter), writes out
`פזמון x2` with the chorus's lines and `מעבר כמו הפתיחה` with the intro's,
and keeps `x4` on its line.

### Negina (Hebrew, shape 2)

- Plain text: a line per box. Unlike Nagnu, a box holds a run of words
  (`לפעמים אני לבד`), not one word.
- `*` marks a held syllable (`רים****`), a `*` alone marks a gap before
  each part's label, and `→` shows the chord direction.
- Labels are `<h3 class="bold">` (`פתיחה`, `בית`, `פזמון`, `מעבר`).
- HTML: a `<div data-col1 …>` per line; `.phrase` boxes with `.chord` and
  `.lyric`; `.join` + `.phrase-cluster` when a chord splits a word (the
  word's pieces carry their own trailing spaces); intro bars as
  `.ss-bars > .ss-bar > .ss-cell > b`; a hidden duplicate of the intro
  (`.ss-hidden`, `display: none`) in the opposite order.

Caspian: the frontend reads the copied HTML (`chordHtmlPaste.ts`): exact
lines, words and bars, checked on the live page. Plain text falls back to
the Nagnu word-per-line reader, now also taking Negina's runs of words and
its `*` gap before labels; line breaks there are guessed.

### Nagnu (Hebrew, shape 2)

Covered by the earlier Nagnu work: one word or word piece per line in plain
text; HTML with `_structured*` classes and `span[data-chord]`. Read by
`nagnuPaste.ts` first, then `word_per_line.py`.

### Ultimate Guitar (English, shape 1)

- Plain text: `[Verse 1]` headers, chord rows over lyrics.
- Windows line ends (`\r\n`) and spacer lines of one space.
- A stray `X` at the end of the checked sheet (from the page).
- HTML: chords are `<span data-name="F">` inside a `<pre>` with generated
  class names. The copied range has none of the markers the UG HTML
  detector looks for (`js-tab-content`, `data-content="chord"`), so a UG
  HTML paste would not be recognised as such; the plain text is what the
  paste box uses anyway.

Caspian: plain text through `chords_over_lyrics.py` (already worked).

### Cifra Club (English/Portuguese, shape 1)

- Every line starts with a zero-width space (U+200B).
- Instrumental runs in brackets: `( F  Dm  Bb  C )`.
- Hyphenated syllables in lyrics (`be-lieved`).
- HTML: `<b data-chord-name="F" …>` inside a `<pre>`.

Caspian: zero-width spaces removed, bracketed runs read as a chord row.

### AZChords (English, shape 1)

- Free text above the song (notes, "E => D#" capo tables), no headers.
- HTML: `span.ch` chords inside `<pre id="content">`.

Caspian: worked already; the notes are left out.

### Chordie (English, shape 2; ChordPro inside)

- Plain text: a line per box, leading and trailing spaces kept, a blank
  line between lyric lines.
- The word "A" right before a chord: `A` / `E` / `mazing`, and "A" is
  also a chord.
- HTML: `div.sheet-line` rows, `span.lyric`, `span.lyric-piece` with
  `span.chord`, `span.lyric-word` when a chord splits a word; notes as
  `.song-note`. The page also holds the ChordPro source in `<pre class="chordpro">`.

Caspian: copied HTML read exactly (checked on the live page);
plain text rebuilt by `fragment_lines.py` from the spaces at the ends of the pieces.

### Songsterr (English, shape 2)

- Plain text like Chordie; spacer lines are a no-break space.
- HTML: `<p class="…_line">`; chords as `label[data-chord]`; chord
  diagrams (`svg[data-chord]`) and a capo switch above the song.

Caspian: as Chordie; diagrams and the capo row are skipped.

### Chordify (chords only, shape 4)

- The chord list is one chord per line with music symbols: `E♭`, `F♯`,
  `Gₘ` (subscript m for minor), `B♭⁷` (superscript digits), `𝄽` for a rest.
- The page's lyrics are one run-on paragraph with no line breaks, and the
  chords-over-lyrics view is behind a tab that was not opened (*not checked*).

Caspian: symbols rewritten to `Eb`, `F#`, `Gm`, `Bb7`; the chords read in rows of four.

### E-Chords (not reached)

The page answered with a bot check (HTTP 403, "Just a moment...") and was
not passed. Its format is *not checked*.

## Where to change things

| Step | File |
| --- | --- |
| Noise removed from any paste | `src/caspian/parsing/paste_cleanup.py` |
| Picking a reader | `WebsitePasteParser` in `src/caspian/parsing/registry.py` |
| Tab4u-style Hebrew rows | `src/caspian/parsing/hebrew_chord_rows.py` |
| English box-per-line | `src/caspian/parsing/fragment_lines.py` |
| Hebrew box-per-line | `src/caspian/parsing/word_per_line.py` |
| English chords over lyrics | `src/caspian/parsing/chords_over_lyrics.py` |
| Copied HTML | `frontend/src/lib/chordHtmlPaste.ts`, `nagnuPaste.ts` |

To add a site: open a song page, read the selection both ways as above, save
a fixture with the same characters (keep invisible ones, `\r\n`, no-break
spaces), add a test, and add the site here.
