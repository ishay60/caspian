import type { ChordAnalysis, ChordLyricsLine, Section } from '../types';
import { getChordColor } from '../lib/chordColor';
import { HEBREW, lineSegments } from '../lib/leadSheet';

/** Chord over lyrics, one line; Hebrew lines run right to left. */
export function LeadSheetLine({ line, chords, size = 'play' }: {
  line: ChordLyricsLine;
  chords: ChordAnalysis[];
  size?: 'play' | 'compact';
}) {
  const color = (sym: string) => {
    const ca = chords.find(c => c.symbol === sym);
    return ca ? getChordColor(ca) : 'var(--color-text)';
  };
  const big = size === 'play';
  const chordStyle = { fontSize: big ? '1.1rem' : '0.95rem', lineHeight: 1.3 };
  const lyricStyle = {
    fontSize: big ? '1.35rem' : '1rem',
    lineHeight: 1.4,
    color: big ? 'var(--color-text)' : 'var(--color-text-secondary)',
  };
  if (line.aligned === false) {
    // No word positions in the source: the chords in playing order, then the line.
    return (
      <div dir={HEBREW.test(line.lyrics) ? 'rtl' : 'ltr'}>
        <div className="flex flex-wrap gap-x-[1.2ch] font-bold">
          {line.chords.map(([, sym], i) => (
            <span key={i} data-testid="play-chord" dir="ltr" style={{ ...chordStyle, color: color(sym) }}>{sym}</span>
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
        <span key={i} className="inline-flex flex-col items-start" style={{ minWidth: seg.chord ? '2.2ch' : undefined }}>
          <span
            data-testid={seg.chord ? 'play-chord' : undefined}
            dir="ltr"
            className="font-bold"
            style={{
              color: seg.chord ? color(seg.chord) : undefined,
              fontSize: big ? '1.1rem' : '0.95rem',
              lineHeight: 1.3,
              minHeight: '1.3em',
              paddingInlineEnd: '0.6ch',
            }}
          >
            {seg.chord ?? ''}
          </span>
          <span
            style={{
              whiteSpace: 'pre',
              fontSize: big ? '1.35rem' : '1rem',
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

/** The whole song to read and play from: section names, chords over lyrics. */
export function PlayView({ sections }: { sections: Section[] }) {
  return (
    <div className="py-6 space-y-8">
      {sections.map((section, i) => {
        if (section.chords.length === 0 && !section.lines?.length) return null;
        return (
          <section key={i} className="space-y-3">
            {section.name.trim() && (
              <h3 className="label" style={{ color: 'var(--color-text-secondary)' }}>{section.name}</h3>
            )}
            {section.lines?.length ? (
              section.lines.map((line, j) => <LeadSheetLine key={j} line={line} chords={section.chords} />)
            ) : (
              <div dir="ltr" className="flex flex-wrap gap-x-4 gap-y-1">
                {section.chords.map((c, j) => (
                  <span key={j} data-testid="play-chord" className="font-bold" style={{ color: getChordColor(c), fontSize: '1.1rem' }}>
                    {c.symbol}
                  </span>
                ))}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}
