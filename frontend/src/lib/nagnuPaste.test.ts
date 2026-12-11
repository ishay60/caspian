import { describe, expect, it } from 'vitest';
import { nagnuHtmlToText } from './nagnuPaste';

// Shapes and class names as on nagnu.co.il (checked 2026-12-10); words made up.
const chord = (c: string) => `<span class="_chord_k31jh_7" data-chord="${c}">${c}</span>`;
const piece = (c: string | null, w: string) =>
  `<div class="_structuredPiece_k31jh_161"><div class="_structuredChordLane_k31jh_138">${c ? chord(c) : ''}</div><div class="_structuredWord_k31jh_142">${w}</div></div>`;
const split = (...pieces: string[]) => `<div class="_structuredSplitWord_k31jh_152">${pieces.join('')}</div>`;
const cell = (w: string) =>
  `<div class="_structuredWordCell_k31jh_142"><div class="_structuredChordLane_k31jh_138"></div><div class="_structuredWord_k31jh_142">${w}</div></div>`;
const line = (...words: string[]) => `<div class="_structuredBlock_k31jh_94"><div class="_structuredLyricLine_k31jh_125">${words.join('')}</div></div>`;
const sep = '<span class="_structuredInstrumentalSep_k31jh_254">|</span>';
const row = (...cs: string[]) =>
  `<div class="_structuredInstrumentalRow_k31jh_215">${sep}${cs.map(c => `<div class="_structuredInstrumentalItem_k31jh_224">${chord(c)}${sep}</div>`).join('')}</div>`;

const SHEET = `<section class="_structuredSection_k31jh_62" data-id="Content">
  <div class="_structuredBlock_k31jh_94"><div class="_structuredPartLabel_k31jh_116">פתיחה</div>
    <div class="_structuredInstrumental_k31jh_206"><div class="_structuredInstrumentalArrow_k31jh_233"></div>${row('Am', 'Dm')}${row('G', 'Am')}</div></div>
  ${line(split(piece('Am', 'שלום')), cell('לך'), split(piece(null, 'י'), piece('G', 'לד')), cell('קטן'))}
  ${line(split(piece('Dm', 'אני')), split(piece(null, 'הול'), piece('C#‎', 'ך')), cell('הביתה'))}
</section>`;

describe('nagnuHtmlToText', () => {
  it('keeps lines, whole words and the chord over each piece', () => {
    expect(nagnuHtmlToText(SHEET)).toBe([
      'פתיחה',
      '| Am | Dm |',
      '| G | Am |',
      '[Am]שלום לך י[G]לד קטן',
      '[Dm]אני הול[C#]ך הביתה',
    ].join('\n'));
  });

  it('reads part of one line, as Chrome copies it (no line element)', () => {
    // Chrome's copied HTML for a selection inside one line: the words alone
    const html = split(piece('Am', 'שלום')) + cell('לך') + split(piece(null, 'י'), piece('G', 'לד'));
    expect(nagnuHtmlToText(html)).toBe('[Am]שלום לך י[G]לד');
  });

  it('puts a repeat mark on the line before it', () => {
    const html = line(split(piece('Am', 'שלום')), cell('לך')) + '<div>×6</div>';
    expect(nagnuHtmlToText(html)).toBe('[Am]שלום לך ×6');
  });

  it('leaves other HTML alone', () => {
    expect(nagnuHtmlToText('')).toBeNull();
    expect(nagnuHtmlToText('<p>Am G</p><p>שלום לך</p>')).toBeNull();
  });
});
