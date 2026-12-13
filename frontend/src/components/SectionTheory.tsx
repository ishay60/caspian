import type { Cadence, KeyChange, Section } from '../types';
import type { Translations } from '../lib/i18n';
import { useSettings } from '../lib/settingsContext';
import { modeAnchor, modeText } from '../lib/modes';

const MODE_NAMES = ['major', 'natural_minor', 'harmonic_minor', 'melodic_minor', 'dorian', 'phrygian', 'phrygian_dominant', 'mixolydian'] as const;

function keyName(k: { root_name: string; mode: string }, t: Translations): string {
  const mode = (MODE_NAMES as readonly string[]).includes(k.mode) ? t[k.mode as typeof MODE_NAMES[number]] : k.mode;
  return `${k.root_name} ${mode}`;
}

function relationText(kc: KeyChange, t: Translations): string {
  switch (kc.relation) {
    case 'dominant': return t.relDominant;
    case 'subdominant': return t.relSubdominant;
    case 'relative': return t.relRelative;
    case 'parallel': return t.relParallel;
    case 'chromatic_mediant': return t.relChromaticMediant;
    default: return t.relOther;
  }
}

function cadenceName(c: Cadence, t: Translations): string {
  switch (c.type) {
    case 'authentic': return t.cadAuthentic;
    case 'plagal': return t.cadPlagal;
    case 'minor_plagal': return t.cadMinorPlagal;
    case 'half': return t.cadHalf;
    default: return c.type;
  }
}

/** The section's key, said only when it differs from the song's, with how it got there. */
export function SectionKeyLine({ section, songKeyRoot, songKeyMode }: {
  section: Section;
  songKeyRoot?: number;
  songKeyMode?: string;
}) {
  const { t } = useSettings();
  const k = section.key;
  const kc = section.key_change;
  const differs = k && (k.root !== songKeyRoot || k.mode !== songKeyMode);
  if (!kc && !differs) return null;
  return (
    <p className="text-sm" data-testid="section-key" style={{ color: 'var(--color-text-secondary)' }}>
      {k && <><span className="font-semibold" style={{ color: 'var(--color-text)' }}>{t.sectionKey}: {keyName(k, t)}</span></>}
      {kc && (
        <>
          {' · '}{t.keyChange} {t.keyChangeFrom} {keyName(kc.from_key, t)}, {relationText(kc, t)}
          {' · '}
          {kc.pivot_symbol
            ? <>{t.pivotChord} <span dir="ltr" className="font-medium">{kc.pivot_symbol} ({kc.pivot_from_numeral} → {kc.pivot_to_numeral})</span></>
            : t.noPivot}
        </>
      )}
    </p>
  );
}

/** The mode a section sounds in, when it has one of its own (a Freygish verse in a minor song). */
export function SectionModeLine({ section }: { section: Section }) {
  const { t } = useSettings();
  const m = section.mode;
  if (!m) return null;
  return (
    <p className="text-sm" data-testid="section-mode" style={{ color: 'var(--color-text-secondary)' }}>
      {t.sectionMode}{' '}
      <a href={modeAnchor(m.mode)} title={t.modeHeardTitle} className="font-semibold underline decoration-1 underline-offset-2" style={{ color: 'var(--color-text)' }}>
        {modeText(m, t)}
      </a>
      {' · '}<span dir="ltr">{m.signature.split(' ').join(', ')}</span>
    </p>
  );
}

/** Line clichés and cadences, for the section's "Analysis details". */
export function SectionTheoryDetails({ section }: { section: Section }) {
  const { t } = useSettings();
  const cliches = section.line_cliches ?? [];
  const cadences = section.cadences ?? [];
  const symbolAt = (i: number) => section.chords[i]?.symbol ?? '';
  return (
    <>
      {cliches.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold mb-0.5">{t.lineCliches}</h3>
          <p className="text-xs mb-1.5" style={{ color: 'var(--color-neutral)' }}>{t.lineClicheDef}</p>
          {cliches.map((lc, i) => (
            <p key={i} className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              <span dir="ltr" className="font-medium" style={{ color: 'var(--color-text)' }}>{lc.notes.join(' – ')}</span>
              {' '}{t.over}{' '}<span dir="ltr">{lc.held_tones.join(', ')}</span>
              {' · '}<span dir="ltr">{lc.chord_symbols.join(' ')}</span>
            </p>
          ))}
        </div>
      )}
      {cadences.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold mb-1.5">{t.cadences}</h3>
          {cadences.map((c, i) => (
            <p key={i} className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              <span className="font-medium" style={{ color: 'var(--color-text)' }}>{cadenceName(c, t)}</span>
              {': '}
              <span dir="ltr">
                {c.type === 'half' ? symbolAt(c.position) : `${symbolAt(c.position - 1)} → ${symbolAt(c.position)}`}
                {' '}({c.numerals}{section.chords[c.position]?.local_key && c.type !== 'half'
                  ? ` ${t.inKey} ${section.chords[c.position]!.local_key!.root_name}` : ''})
              </span>
            </p>
          ))}
        </div>
      )}
    </>
  );
}
