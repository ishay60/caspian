import { useMemo } from 'react';
import type { Key, ModeInfo, Section } from '../types';
import { modeAnchor, modeText } from '../lib/modes';
import { buildTeacherNotes, type DeviceId, type Example, type Place } from '../lib/teacherNotes';
import { LEARN_TOPICS } from '../lib/learnContent';
import { keyName } from '../lib/chordWhy';
import { sectionHeading } from '../lib/sectionName';
import { useSettings } from '../lib/settingsContext';
import type { Translations } from '../lib/i18n';
import type { HarmonicFunction } from '../lib/chordColor';
import { FunctionMark } from './FunctionMark';

const FN: Partial<Record<DeviceId, HarmonicFunction>> = {
  secondary_dominant: 'secondary_dominant', borrowed: 'borrowed', deceptive: 'deceptive', diminished: 'diminished',
};

function relationText(relation: string, t: Translations): string {
  switch (relation) {
    case 'dominant': return t.relDominant;
    case 'subdominant': return t.relSubdominant;
    case 'relative': return t.relRelative;
    case 'parallel': return t.relParallel;
    case 'chromatic_mediant': return t.relChromaticMediant;
    default: return t.relOther;
  }
}

function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => values[k] ?? m);
}

/**
 * A teacher's summary of the song at the top of the page: form, keys, and the
 * few devices worth pointing out, each linked to its Learn topic and to the
 * chords where it happens. Built from the analysis, so it says only what the
 * colours on the sheet say.
 */
export function TeacherNotes({ sections, songKey, modalColor, mode, onShow }: {
  sections: Section[];
  songKey: Key | null;
  modalColor?: 'mixolydian' | 'dorian' | null;
  /** The mode the song sounds in (newer servers; wins over modalColor). */
  mode?: ModeInfo | null;
  /** Show a chord on the sheet (scroll to it and select it). */
  onShow: (s: number, c: number) => void;
}) {
  const { t, language } = useSettings();
  const songMode = mode?.mode ?? modalColor ?? null;
  const notes = useMemo(() => buildTeacherNotes(sections, songKey, songMode), [sections, songKey, songMode]);
  if (notes.form.length === 0) return null;
  // Untitled sections (Tab4u) are numbered among themselves: חלק 1, 2, 3. Only those with chords count,
  // since only they appear here (a lyrics-only block would otherwise leave a gap: 1, 2, 4).
  // "section_5" and "default" are names made up by the reader, not by the sheet: untitled too
  // (the AI write-up numbers them the same way).
  const isUntitled = (n: string) => /^(section_\d+|default)?$/.test(n.trim());
  const untitled = sections.map((x, i) => (isUntitled(x.name) && x.chords.length > 0 ? i : -1)).filter(i => i >= 0);
  const name = (n: string, s: number) => (isUntitled(n) ? `${t.part} ${untitled.indexOf(s) + 1}` : sectionHeading(n, t));
  // A name that comes back ("Verse", "Verse") is told apart by its turn: "Verse 2",
  // or "Middle 8 (2)" when the name already ends in a number.
  const placeName = (p: { s: number; section: string }) => {
    const base = name(p.section, p.s);
    if (isUntitled(p.section)) return base;
    const same = sections.filter(x => x.name === p.section).length;
    if (same < 2) return base;
    const turn = sections.slice(0, p.s + 1).filter(x => x.name === p.section).length;
    return /\d$/.test(base) ? `${base} (${turn})` : `${base} ${turn}`;
  };
  const example = (e: Example) => (e.key ? `${e.text} ${fill(t.tnInKey, { key: keyName(e.key, t) })}` : e.text);
  const title = (id: string) => LEARN_TOPICS.find(x => x.id === id)?.title[language] ?? id;
  const deviceName = (id: DeviceId) => (id === 'key_cycle' ? t.keyCycle : title(LEARN_TOPICS.some(x => x.id === id) ? id : 'other'));

  const placeButton = (p: Place) => (
    <button
      key={`${p.s}-${p.c}`} type="button" className="underline underline-offset-2 cursor-pointer"
      data-testid="tn-place" onClick={() => onShow(p.s, p.c)}
      title={fill(t.tnShowChord, { chord: p.symbol, section: placeName(p) })}
    >
      {placeName(p)}
    </button>
  );

  return (
    <details className="mt-6 rounded-lg border px-4 py-3 text-sm" style={{ borderColor: 'var(--color-border)' }} data-testid="teacher-notes">
      <summary className="cursor-pointer font-semibold text-base" title={t.teacherNotesHelp}>{t.teacherNotes}</summary>
      <dl className="mt-3 space-y-3">
        <div>
          <dt className="font-semibold">{t.tnForm}</dt>
          <dd className="m-0" data-testid="tn-form">
            {notes.form.map((part, i) => (
              <span key={part.s}>
                {i > 0 && ' · '}
                <bdi>
                  {name(part.name, part.s)}
                  {notes.repeats && ` (${part.letter})`}
                  {part.times > 1 && ` ×${part.times}`}
                </bdi>
              </span>
            ))}
            {notes.repeats && <p className="m-0 mt-1" style={{ color: 'var(--color-text-secondary)' }}>{t.tnFormLetters}</p>}
          </dd>
        </div>
        {songKey && (
          <div>
            <dt className="font-semibold">{t.tnKey}</dt>
            <dd className="m-0" data-testid="tn-key">
              <bdi dir="ltr">{keyName(songKey, t)}</bdi>
              {mode
                ? <>{', '}<a href={modeAnchor(mode.mode)} className="underline">{fill(t.tnFeel, { mode: modeText(mode, t) })}</a></>
                : modalColor && <>{', '}<a href="#learn-modes" className="underline">{fill(t.tnFeel, { mode: t[modalColor] })}</a></>}
              {notes.moves.length + notes.visits.length > 0 && (
                <ul className="m-0 mt-1 ps-5 list-disc space-y-0.5">
                  {notes.moves.map(m => (
                    <li key={`m${m.s}`}>
                      <button type="button" className="underline underline-offset-2 cursor-pointer text-start" onClick={() => onShow(m.s, 0)}>
                        {m.home
                          ? fill(t.tnReturns, { section: placeName({ s: m.s, section: m.section }), key: keyName(m.to, t) })
                          : fill(t.tnMoves, { section: placeName({ s: m.s, section: m.section }), key: keyName(m.to, t), relation: relationText(m.relation, t) })}
                      </button>
                    </li>
                  ))}
                  {notes.visits.slice(0, 4).map(v => (
                    <li key={`v${v.s}-${v.c}`}>
                      <button type="button" className="underline underline-offset-2 cursor-pointer text-start" onClick={() => onShow(v.s, v.c)}>
                        {fill(t.tnVisits, { section: placeName({ s: v.s, section: v.section }), key: keyName(v.key, t), approach: v.approach }).replace(/ \(none\)$/, '')}
                      </button>
                    </li>
                  ))}
                  <li className="list-none"><a href="#learn-key_area" className="underline" style={{ color: 'var(--color-text-secondary)' }}>{title('key_area')}</a></li>
                </ul>
              )}
            </dd>
          </div>
        )}
        <div>
          <dt className="font-semibold">{t.tnPointOut}</dt>
          <dd className="m-0">
            {notes.devices.length === 0 ? (
              <p className="m-0" data-testid="tn-diatonic">{t.tnAllDiatonic}</p>
            ) : (
              <ul className="m-0 mt-1 space-y-2" data-testid="tn-devices">
                {notes.devices.map(d => (
                  <li key={d.id} data-testid={`tn-${d.id}`}>
                    <span className="inline-flex items-center gap-1.5">
                      {FN[d.id] && <FunctionMark fn={FN[d.id]!} size={10} />}
                      <a href={`#learn-${d.learn}`} className="font-semibold underline">{deviceName(d.id)}</a>
                    </span>
                    {' · '}{d.count === 1 ? t.tnOnce : fill(t.tnTimes, { n: String(d.count) })}
                    {': '}{d.examples.map((e, i) => <span key={i}>{i > 0 && ', '}<bdi>{example(e)}</bdi></span>)}
                    <div className="flex flex-wrap gap-x-3" style={{ color: 'var(--color-text-secondary)' }}>
                      {d.places.slice(0, 4).map(placeButton)}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
      </dl>
    </details>
  );
}
