/**
 * Read a chord sheet copied from Nagnu (nagnu.co.il) out of the copied HTML.
 *
 * Nagnu draws every word, and every piece of a word a chord lands inside,
 * as its own box with the chord above it. Copied as plain text, each box
 * becomes a line ("Am / היי, / אני / כ / G / בר"), which loses where lines end
 * and which pieces make one word. The copied HTML still has both, so this
 * turns it into inline chords, one sheet line per line:
 *
 *   פתיחה
 *   | Am | Dm |
 *   [Am]היי, אני כ[G]בר לא תינוק
 *
 * Elements are found by Nagnu's class names (e.g. "_structuredLyricLine_k31jh_125"),
 * matched without the generated suffix.
 */

const KINDS = [
  'structuredPartLabel',
  'structuredInstrumentalRow',
  'structuredLyricLine',
  'structuredSplitWord',
  'structuredWordCell',
  'structuredPiece',
  'structuredWord',
] as const;
type Kind = (typeof KINDS)[number];

function kindOf(el: Element): Kind | null {
  for (const cls of Array.from(el.classList)) {
    const name = cls.replace(/^_/, '').replace(/_[A-Za-z0-9]+_\d+$/, '');
    if ((KINDS as readonly string[]).includes(name)) return name as Kind;
  }
  return null;
}

const clean = (s: string) => s.replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, '').replace(/\s+/g, ' ').trim();
const REPEAT = /^[x×X]\s*\d+$/;

/** A word: its pieces in order, each with the chord above it ("כ[G]בר"). */
function wordText(el: Element): string {
  const pieces = kindOf(el) === 'structuredWordCell'
    ? [el]
    : Array.from(el.querySelectorAll('*')).filter(e => kindOf(e) === 'structuredPiece');
  return pieces.map(piece => {
    const chord = piece.querySelector('[data-chord]')?.getAttribute('data-chord');
    const word = Array.from(piece.querySelectorAll('*')).find(e => kindOf(e) === 'structuredWord');
    return (chord ? `[${clean(chord)}]` : '') + clean(word?.textContent ?? '');
  }).join('');
}

/** The sheet as inline-chord text, or null if the HTML isn't a Nagnu sheet. */
export function nagnuHtmlToText(html: string): string | null {
  if (!html.includes('data-chord') || !/_structured(Word|Piece|InstrumentalItem)/.test(html)) return null;
  const doc = new DOMParser().parseFromString(html, 'text/html');

  const lines: string[] = [];
  let tokens: string[] = [];
  const endLine = () => {
    const line = tokens.join(' ').trim();
    if (line) {
      // "×6" on its own belongs to the line before it
      if (REPEAT.test(line) && lines.length) lines[lines.length - 1] += ` ${line}`;
      else lines.push(line);
    }
    tokens = [];
  };

  const walk = (node: Node, inRow: boolean, inLine: boolean) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const t = clean(node.textContent ?? '');
      if (t) tokens.push(t);
      return;
    }
    if (!(node instanceof Element)) return;
    if (['STYLE', 'SCRIPT', 'BUTTON'].includes(node.tagName)) return;
    const kind = kindOf(node);
    const chord = node.getAttribute('data-chord');
    if (chord) {
      tokens.push(inRow ? clean(chord) : `[${clean(chord)}]`);
      return;
    }
    if (kind === 'structuredSplitWord' || kind === 'structuredWordCell') {
      tokens.push(wordText(node));
      return;
    }
    const isLine = kind === 'structuredPartLabel' || kind === 'structuredInstrumentalRow' || kind === 'structuredLyricLine';
    if (isLine) endLine();
    node.childNodes.forEach(child => walk(child, inRow || kind === 'structuredInstrumentalRow', inLine || isLine));
    if (isLine || (!inLine && /^(DIV|P|H\d|LI|SECTION|BR)$/.test(node.tagName))) endLine();
  };
  walk(doc.body, false, false);
  endLine();

  const text = lines
    // a row of bars reads "| Am | Dm |": no space doubled around the pipes
    .map(l => (l.startsWith('|') ? l.replace(/\s*\|\s*/g, ' | ').trim() : l))
    .join('\n');
  return /\[[A-G]/.test(text) || /^\|/m.test(text) ? text : null;
}
