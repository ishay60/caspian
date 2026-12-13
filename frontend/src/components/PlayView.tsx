import { Fragment, type CSSProperties } from 'react';
import type { ChordAnalysis, ChordLyricsLine, ModeName, Section, TabStaff } from '../types';
import { TabNotes } from './TabNotes';
import { getChordColor } from '../lib/chordColor';
import { HEBREW, lineSegments } from '../lib/leadSheet';
import { SectionKeyLine, SectionModeLine } from './SectionTheory';
import { sectionHeading } from '../lib/sectionName';
import { useSettings, useWords } from '../lib/settingsContext';
import { modeName } from '../lib/modes';
import { LoopButton, LoopControls } from './SectionLoop';
import { useSectionLoop } from '../lib/useSectionLoop';

/** A line's chords in reading (playing) order, as LeadSheetLine shows them. */
function readingChords(line: ChordLyricsLine): string[] {
  return line.aligned === false
    ? line.chords.map(([, sym]) => sym)
    : lineSegments(line).flatMap(seg => (seg.chord ? [seg.chord] : []));
}

/** Where each shown chord sits in the section's chord list: the next chord
 * with that name, so repeats map to the right occurrence. -1: not found. */
function indexer(chords: ChordAnalysis[]) {
  let next = 0;
  return (sym: string) => {
    const j = chords.findIndex((c, i) => i >= next && c.symbol === sym);
    if (j >= 0) { next = j + 1; return j; }
    return chords.findIndex(c => c.symbol === sym);
  };
}

interface Pick {
  /** Section chord index of each chord in the line, in reading order. */
  indices: number[];
  selected: number | null;
  onSelect: (c: number) => void;
  /** The chord sounding now while the section loops. */
  playing?: number | null;
  /** The mode a chord is a signature chord of (bVII in Mixolydian), shown as a small dot. */
  modeOf?: (c: number) => ModeName | null | undefined;
}

/** A chord name; a button when it can be tapped to see what it's doing. */
function ChordName({ sym, k, pick, style }: { sym: string; k: number; pick?: Pick; style: CSSProperties }) {
  const c = pick?.indices[k] ?? -1;
  if (!pick || c < 0) return <span data-testid="play-chord" dir="ltr" style={style}>{sym}</span>;
  const pressed = pick.selected === c;
  const now = pick.playing === c;
  const mode = pick.modeOf?.(c);
  return (
    <button
      type="button"
      data-testid="play-chord"
      dir="ltr"
      aria-pressed={pressed}
      aria-current={now ? 'true' : undefined}
      data-playing={now ? 'true' : undefined}
      onClick={() => pick.onSelect(c)}
      className="font-bold cursor-pointer"
      style={{
        ...style,
        background: 'none', border: 0, font: 'inherit', fontWeight: 700,
        // a bigger tap target without moving the layout
        padding: '0.2em 0.25em', margin: '-0.2em -0.25em',
        borderRadius: '6px',
        backgroundColor: now ? 'color-mix(in srgb, currentColor 18%, transparent)' : undefined,
        transition: 'background-color 80ms',
        textDecoration: pressed ? 'underline' : undefined,
        textDecorationThickness: '2px',
        textUnderlineOffset: '4px',
      }}
    >
      {sym}
      {mode && <ModeDot mode={mode} />}
    </button>
  );
}

/** The small dot on a mode's signature chord (F in a G Mixolydian song). */
function ModeDot({ mode }: { mode: ModeName }) {
  const { t } = useSettings();
  const label = t.modeSignatureShort.replace('{mode}', modeName(mode, t));
  return (
    <>
      <span aria-hidden title={label} data-testid="mode-signature-mark" className="inline-block rounded-full"
            style={{ width: '0.3em', height: '0.3em', backgroundColor: 'currentColor', opacity: 0.7, marginInlineStart: '0.12em', verticalAlign: 'super' }} />
      <span className="sr-only">, {label}</span>
    </>
  );
}

/** Chord over lyrics, one line; Hebrew lines run right to left. */
export function LeadSheetLine({ line, chords, size = 'play', pick }: {
  line: ChordLyricsLine;
  chords: ChordAnalysis[];
  size?: 'play' | 'compact';
  pick?: Pick;
}) {
  const color = (sym: string) => {
    const ca = chords.find(c => c.symbol === sym);
    return ca ? getChordColor(ca) : 'var(--color-text)';
  };
  const big = size === 'play';
  const chordStyle = { fontSize: big ? 'calc(1.1rem * var(--play-scale, 1))' : '0.95rem', lineHeight: 1.3 };
  const lyricStyle = {
    fontSize: big ? 'calc(1.35rem * var(--play-scale, 1))' : '1rem',
    lineHeight: 1.4,
    color: big ? 'var(--color-text)' : 'var(--color-text-secondary)',
  };
  let k = 0; // reading-order position of the next chord on the line
  if (line.aligned === false) {
    // No word positions in the source: the chords in playing order, then the line.
    return (
      <div dir={HEBREW.test(line.lyrics) ? 'rtl' : 'ltr'}>
        <div className="flex flex-wrap gap-x-[1.2ch] font-bold">
          {line.chords.map(([, sym], i) => (
            <ChordName key={i} sym={sym} k={i} pick={pick} style={{ ...chordStyle, color: color(sym) }} />
          ))}
        </div>
        {line.lyrics && <div style={lyricStyle}>{line.lyrics}</div>}
      </div>
    );
  }
  return (
    <div
      dir={HEBREW.test(line.lyrics) ? 'rtl' : 'ltr'}
      className="flex flex-wrap items-end"
      style={{ rowGap: big ? '0.4rem' : '0.15rem' }}
    >
      {lineSegments(line).map((seg, i) => (
        // maxWidth: a long stretch of words wraps inside its segment instead of
        // pushing the page wider than the screen (which shrank the header on phones).
        <span key={i} className="inline-flex flex-col items-start" style={{ minWidth: seg.chord ? '2.2ch' : undefined, maxWidth: '100%' }}>
          <span
            dir="ltr"
            className="font-bold"
            style={{ ...chordStyle, minHeight: '1.3em', paddingInlineEnd: '0.6ch' }}
          >
            {seg.chord && <ChordName sym={seg.chord} k={k++} pick={pick} style={{ color: color(seg.chord) }} />}
          </span>
          <span
            style={{
              whiteSpace: 'pre-wrap',
              overflowWrap: 'anywhere',
              fontSize: big ? 'calc(1.35rem * var(--play-scale, 1))' : '1rem',
              lineHeight: 1.4,
              minHeight: '1.4em',
              color: big ? 'var(--color-text)' : 'var(--color-text-secondary)',
            }}
          >
            {seg.text}
          </span>
        </span>
      ))}
    </div>
  );
}

/** The whole song to read and play from: section names, chords over lyrics.
 * With onSelect, each chord can be tapped to see what it's doing. */
export function PlayView({ sections, selected = null, onSelect, textScale = 1, tabsBySection = [], onEditStaff }: {
  sections: Section[];
  /** Tablature in each section, as written on the fetched sheet. */
  tabsBySection?: TabStaff[][];
  selected?: { s: number; c: number } | null;
  onSelect?: (s: number, c: number) => void;
  /** Text size, as a multiple of the normal play size. */
  textScale?: number;
  /** Replace a staff's text on the sheet and analyze again. */
  onEditStaff?: (lines: string[], text: string) => void;
}) {
  const t = useWords();
  const loop = useSectionLoop();
  return (
    <div className="pt-6 pb-24 space-y-8" style={{ ['--play-scale' as string]: textScale }}>
      {sections.map((section, i) => {
        const tabs = tabsBySection[i] ?? [];
        if (section.chords.length === 0 && !section.lines?.length && tabs.length === 0) return null;
        const indexOf = indexer(section.chords);
        const pick = (indices: number[]): Pick | undefined => onSelect && {
          indices,
          selected: selected?.s === i ? selected.c : null,
          onSelect: c => onSelect(i, c),
          playing: loop.state?.s === i ? loop.state.c : null,
          modeOf: c => section.chords[c]?.mode_signature,
        };
        const chordStyle = { fontSize: 'calc(1.1rem * var(--play-scale, 1))', lineHeight: 1.3 };
        return (
          <section key={i} id={`section-${i + 1}`} className="space-y-3 scroll-mt-24">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              {sectionHeading(section.name, t) && (
                <h3 className="label" style={{ color: 'var(--color-text-secondary)' }}>{sectionHeading(section.name, t)}</h3>
              )}
              <LoopButton loop={loop} s={i} chords={section.chords} />
            </div>
            {loop.state?.s === i && <LoopControls loop={loop} />}
            {section.key_change && <SectionKeyLine section={section} />}
            {section.mode && <SectionModeLine section={section} />}
            {section.lines?.length && tabs.some(tab => tab.line === 0) ? (
              <TabNotes tabs={tabs.filter(tab => tab.line === 0)} inline onEditStaff={onEditStaff} />
            ) : null}
            {section.lines?.length ? (
              section.lines.map((line, j) => {
                // A staff that sits after this line on the sheet comes right under it.
                const after = tabs.filter(tab => tab.line === j + 1);
                return (
                  <Fragment key={j}>
                    <LeadSheetLine line={line} chords={section.chords} pick={pick(readingChords(line).map(indexOf))} />
                    {after.length > 0 && <TabNotes tabs={after} inline onEditStaff={onEditStaff} />}
                  </Fragment>
                );
              })
            ) : section.chords.length > 0 && (
              <div dir="ltr" className="flex flex-wrap gap-x-4 gap-y-1 font-bold">
                {section.chords.map((c, j) => (
                  <ChordName key={j} sym={c.symbol} k={j} pick={pick(section.chords.map((_, n) => n))} style={{ ...chordStyle, color: getChordColor(c) }} />
                ))}
              </div>
            )}
            {(() => {
              // Staves before the first line, or with no place among the lines, go at the end.
              const placed = section.lines?.length ?? 0;
              const rest = placed === 0 ? tabs : tabs.filter(tab => tab.line == null || tab.line < 0 || tab.line > placed);
              return rest.length > 0 && <TabNotes tabs={rest} inline onEditStaff={onEditStaff} />;
            })()}
          </section>
        );
      })}
    </div>
  );
}
