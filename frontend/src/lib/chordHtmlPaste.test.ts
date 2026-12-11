import { describe, expect, it } from 'vitest';
import { chordElementsHtmlToText, chordSheetFromHtml } from './chordHtmlPaste';

// Element shapes and class names as copied from each site on 2026-12-10
// (docs/paste-formats.md). Amazing Grace is in the public domain; the Hebrew
// words are made up.

describe('Negina (negina.co.il)', () => {
  const phrase = (chord: string | null, lyric: string, join = false) =>
    `<div class="phrase${join ? ' join' : ''}${chord && !lyric.trim() ? ' noLyric' : ''}">` +
    (chord ? `<div class="chord" style="font-size: 15px;">${chord}</div>` : '') +
    `<div class="lyric" style="font-size: 19px;">${lyric}</div></div>`;
  const line = (...phrases: string[]) => `<div data-col1="1" data-col2="1" data-col3="1">${phrases.join('')}</div>`;
  const label = (name: string) => line(`<div class="phrase"><div class="lyric"><h3 class="bold">${name}</h3></div></div>`);
  const gap = line('<div class="phrase"><div class="lyric"><span class="gutter">*</span></div></div>');
  const bars = (...chords: string[]) =>
    `<div class="ss-bars ss-bars--fit" dir="ltr" data-pass="0"><span class="chord-direction-arrow ss-arrow">→</span>` +
    chords.map((c, k) => `<span class="ss-bar"><span class="ss-cell" data-k="${k * 4}"><b>${c}</b></span><span class="ss-cell is-hold" data-k="${k * 4 + 1}"></span></span>`).join('') +
    `</div>`;
  // Negina's hidden copy of the intro, in the reverse order
  const hidden = `<div data-col1="1" class="noTextLine ss-hidden">${phrase('Gm6', '')}${phrase('D(add2)', '')}<span class="chord-direction-arrow">→</span></div>`;

  const SHEET = `<div class="song-text__wrp song-text__wrp_col-1 show-chord" data-version="original"><div class="column"><div class="section">
    ${label('פתיחה')}${hidden}${bars('D(add2)', 'F#m7', 'G(add2)', 'Gm6')}${gap}${label('בית')}
    ${line(phrase('D(add2)', ' '), phrase(null, 'הנה בא הבוקר'), phrase('F#m7', ' '))}
    ${line(phrase(null, 'אל '), `<span class="phrase-cluster">${phrase(null, 'ה')}${phrase('G(add2)', 'חלון<span class="gutter">*</span><span class="gutter">*</span> ', true)}</span>`, phrase(null, 'של הבית'))}
  </div></div></div>`;

  it('keeps lines, labels, bars and the chord inside a word', () => {
    expect(chordSheetFromHtml(SHEET)).toBe([
      'פתיחה',
      '| D(add2) | F#m7 | G(add2) | Gm6 |',
      'בית',
      '[D(add2)] הנה בא הבוקר[F#m7]',
      'אל ה[G(add2)]חלון של הבית',
    ].join('\n'));
  });
});

describe('Chordie (chordie.com)', () => {
  const piece = (c: string, w: string) => `<span class="lyric-piece"><span class="chord">${c}</span><span class="lyric">${w}</span></span>`;
  const text = (w: string) => `<span class="lyric">${w}</span>`;
  const line = (...parts: string[]) => `<div class="sheet-line section-verse kind-text has-chords">${parts.join('')}\n</div>`;
  const SHEET = `<section class="song-sheet reader-compact-lines">
    <div class="sheet-line section-verse kind-comment song-note" role="note"><span class="lyric">E =&gt; D#</span>\n</div>
    ${line(text(' '), `<span class="lyric-word">${text('A')}${piece('E', 'mazing')}</span>`, text(' Grace, how '), piece('A', 'sweet'), text(' the '), piece('E', 'sound,'))}
    ${line(text(' That saved a wretch like '), piece('B7', 'me.'))}
    ${line(text(' And Grace, my fears '), `<span class="lyric-word">${text('re')}${piece('B7', 'lieved.')}</span>`)}
  </section>`;

  it('reads the word "A" as a word and joins split words', () => {
    expect(chordSheetFromHtml(SHEET)).toBe([
      'E => D#',
      'A[E]mazing Grace, how [A]sweet the [E]sound,',
      'That saved a wretch like [B7]me.',
      'And Grace, my fears re[B7]lieved.',
    ].join('\n'));
  });
});

describe('Songsterr (songsterr.com)', () => {
  const chord = (c: string, w: string) =>
    `<span class="JCGqHW_block JCGqHW_blockChord"><span class="o2eIFa_wrap"><label for="diagram${c}" data-chord="${c}"><span class="o2eIFa_middle">${c}</span></label></span><span class="JCGqHW_text">${w}</span></span>`;
  const plain = (w: string) =>
    `<span class="JCGqHW_block JCGqHW_blockText"><span class="JCGqHW_wrap"><span class="JCGqHW_placeholder">&nbsp;</span></span><span class="JCGqHW_text">${w}</span></span>`;
  const SHEET = `<main class="yy3nYW_chords">
    <div class="yy3nYW_tuningCapoRow"><div class="JCGqHW_lineText yy3nYW_capo"><span class="FsROIG_capoLabel">Capo OFF</span></div></div>
    <div class="OoXWSq_diagrams"><div class="OoXWSq_cell"><div class="OoXWSq_name">E</div><svg data-chord="E"></svg></div></div>
    <section class="yy3nYW_section">
      <p class="JCGqHW_line">${plain('A')}${chord('E', 'mazing Grace, how ')}${chord('A', 'sweet the ')}${chord('E', 'sound,')}</p>
      <p class="JCGqHW_line">${plain('How ')}${chord('E', 'precious did that ')}${chord('A', 'Grace ap')}${chord('E', 'pear')}</p>
    </section></main>`;

  it('skips the capo switch and chord diagrams and keeps each line', () => {
    expect(chordSheetFromHtml(SHEET)).toBe([
      'A[E]mazing Grace, how [A]sweet the [E]sound,',
      'How [E]precious did that [A]Grace ap[E]pear',
    ].join('\n'));
  });
});

describe('sites whose plain text is already right', () => {
  it('leaves a <pre> sheet (Ultimate Guitar) to the plain text', () => {
    const ug = `<pre class="k_vI3 KLhHx">[Verse 1]\n     <span data-name="F" class="eSJpP">F</span>       <span data-name="C7" class="eSJpP">C7</span>\nAmazing Grace</pre>`;
    expect(chordSheetFromHtml(ug)).toBeNull();
  });

  it('leaves HTML with no chord elements alone', () => {
    expect(chordElementsHtmlToText('<div>Verse 1<br>Amazing grace how sweet the sound</div>')).toBeNull();
  });
});
