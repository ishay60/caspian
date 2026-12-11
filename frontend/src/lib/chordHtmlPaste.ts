/**
 * Read a chord sheet out of the HTML a browser copies from a chord site.
 *
 * Several sites draw each chord as its own element above the words it is
 * on, so their plain-text copy puts every chord and every run of words on a
 * line of its own, and the lyric lines are lost. The copied HTML still says
 * which element is a chord and where each line ends, so this rebuilds the
 * sheet as inline chords, one line per lyric line:
 *
 *   [Am]Hello, I [G]said
 *
 * Shapes seen on the live sites (2026-12-10, see docs/paste-formats.md):
 * - Nagnu: read by nagnuHtmlToText (its own word boxes).
 * - Negina: a <div> per line, `.phrase` boxes with `.chord` and `.lyric`,
 *   `.ss-bars` rows of bars, `.gutter` "*" hold marks, and a hidden copy of
 *   the intro (`.ss-hidden`).
 * - Chordie: `.sheet-line` rows of `.lyric` and `.lyric-piece` with `.chord`.
 * - Songsterr: a <p> per line, chords as `label[data-chord]`.
 * Sheets that keep chords over lyrics in a <pre> (Ultimate Guitar, Cifra
 * Club, AZChords) copy well as plain text, so they are left to it.
 */

import { nagnuHtmlToText } from './nagnuPaste';

const clean = (s: string) => s.replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, '').replace(/\s+/g, ' ');

const SKIP_TAGS = new Set(['STYLE', 'SCRIPT', 'BUTTON', 'SVG', 'SELECT', 'OPTION', 'NOSCRIPT', 'INPUT', 'TEMPLATE']);
// Hidden copies, hold marks, arrows, chord diagrams, capo switches
const SKIP_CLASS = /(^|[-_])(ss-hidden|gutter|chord-direction-arrow|ss-arrow|diagrams?|capo\w*|tuning\w*)$/i;
// Boxes inside a line: never a line of their own
const INLINE_CLASS = /(^|[-_])(phrase|phrase-cluster|join|lyric|lyric-piece|lyric-word|chord|block\w*|wrap|text|placeholder|middle|noLyric|noText)$/i;
const BLOCK_TAGS = /^(P|DIV|LI|H[1-6]|TR|SECTION|ARTICLE|MAIN|HEADER|FOOTER|TABLE|UL|OL)$/;

const classes = (el: Element) => Array.from(el.classList);
const hasClass = (el: Element, re: RegExp) => classes(el).some(c => re.test(c));

function isChord(el: Element): boolean {
  if (el.hasAttribute('data-chord')) return true;
  return classes(el).some(c => /^(?:_?[A-Za-z0-9]+_)?chord$/i.test(c));
}

function isLine(el: Element): boolean {
  if (!BLOCK_TAGS.test(el.tagName)) return false;
  if (el.tagName === 'DIV' && el.classList.length && classes(el).every(c => INLINE_CLASS.test(c))) return false;
  return true;
}

/** The sheet as inline-chord text, or null if the HTML has no chord elements to read. */
export function chordElementsHtmlToText(html: string): string | null {
  if (!html || /<pre[\s>]/i.test(html)) return null;
  if (!/data-chord|class="[^"]*\bchord\b/i.test(html)) return null;
  const doc = new DOMParser().parseFromString(html, 'text/html');

  const lines: string[] = [];
  let parts: string[] = [];
  const endLine = () => {
    const line = parts.join('').replace(/\s+/g, ' ').trim();
    if (line) lines.push(line);
    parts = [];
  };

  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      parts.push(clean(node.textContent ?? ''));
      return;
    }
    if (!(node instanceof Element)) return;
    if (SKIP_TAGS.has(node.tagName.toUpperCase()) || hasClass(node, SKIP_CLASS)) return;
    if (node.getAttribute('aria-hidden') === 'true' || node.hasAttribute('hidden')) return;
    if (node.tagName === 'BR') {
      endLine();
      return;
    }
    if (classes(node).includes('ss-bars')) {
      // Negina's row of bars: "| D | F#m7 | G |"
      endLine();
      const bars = Array.from(node.querySelectorAll('.ss-bar'))
        .map(bar => Array.from(bar.querySelectorAll('b')).map(b => clean(b.textContent ?? '').trim()).filter(Boolean).join(' '))
        .filter(Boolean);
      if (bars.length) lines.push(`| ${bars.join(' | ')} |`);
      return;
    }
    if (isChord(node)) {
      const name = clean(node.getAttribute('data-chord') || node.textContent || '').trim();
      if (name) parts.push(`[${name}]`);
      return;
    }
    const line = isLine(node);
    if (line) endLine();
    node.childNodes.forEach(walk);
    if (line) endLine();
  };
  walk(doc.body);
  endLine();

  const text = lines.join('\n');
  return (text.match(/\[[A-G]/g) ?? []).length >= 3 ? text : null;
}

/** A pasted chord sheet read from the copied HTML, or null to paste the plain text as is. */
export function chordSheetFromHtml(html: string): string | null {
  if (!html) return null;
  return nagnuHtmlToText(html) ?? chordElementsHtmlToText(html);
}
