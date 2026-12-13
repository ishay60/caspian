import type { ChordAnalysis, Key } from '../types';
import { useSettings } from '../lib/settingsContext';
import { bassMotionLabel, localizeDetail } from '../lib/localizeDetail';
import { getChordColor, getChordFunction, harmonicFunctions } from '../lib/chordColor';
import { PianoKeyboard } from './PianoKeyboard';
import { GuitarDiagram } from './GuitarDiagram';
import { ChordSubstitutionPanel } from './ChordSubstitutionPanel';
import { FunctionMark } from './FunctionMark';
import { harmonicRoleName } from '../lib/harmonicRole';
import { choiceKey, orderByChoice, setBorrowedChoice, useBorrowedChoice } from '../lib/borrowedChoice';
import { chordWhy, plainChord } from '../lib/chordWhy';
import { playChordsInTurn } from '../lib/playbackEngine';
import { learnAnchor } from '../lib/learnContent';
import { modeAnchor, modeName } from '../lib/modes';

interface Props {
  chord: ChordAnalysis;
  keyInfo: Key;
  prevChord?: string;
  nextChord?: string;
  onApplySubstitution?: (newChord: string) => void;
  /** Optional context line, e.g. the section name */
  context?: string;
}

/** Everything about one chord: what it is, what it does, and what could replace it. */
export function ChordDetailPanel({ chord, keyInfo, prevChord, nextChord, onApplySubstitution, context }: Props) {
  const { notation, t, language } = useSettings();
  const color = getChordColor(chord);
  const fn = getChordFunction(chord);
  const fnInfo = harmonicFunctions(t).find(f => f.id === fn);
  const fnName = fnInfo?.name ?? t.otherNonDiatonic;
  const choice = useBorrowedChoice(keyInfo, chord.symbol);
  const interps = orderByChoice(chord.interpretations, choice);
  // Only offer a pick when the analysis gives more than one source.
  const canPick = chord.interpretations.filter(i => i.type === 'borrowed').length > 1;
  const pickKey = choiceKey(keyInfo, chord.symbol);

  const why = chordWhy({ ...chord, interpretations: interps }, keyInfo, t, prevChord, nextChord);
  const plain = plainChord(chord, keyInfo);

  const facts: [string, React.ReactNode][] = [];
  const role = harmonicRoleName(chord.harmonic_function, t);
  if (role) facts.push([t.harmonicRole, role]);
  if (chord.bass_motion_from_previous) {
    facts.push([t.bassMotion, bassMotionLabel(chord.bass_motion_from_previous, language)]);
  }
  if (chord.common_tones_with_previous.length > 0) {
    facts.push([t.commonTonesPrev, chord.common_tones_with_previous.join(', ')]);
  }
  if (chord.common_tones_with_next.length > 0) {
    facts.push([t.commonTonesNext, chord.common_tones_with_next.join(', ')]);
  }

  return (
    <article className="chord-detail-panel space-y-5" aria-label={`${chord.symbol} ${chord.roman_numeral}`}>
      <header>
        <div className="flex items-baseline gap-3 flex-wrap">
          <h2 className="display text-[3.5rem]" style={{ color }}>{chord.symbol}</h2>
          <span className="text-xl font-medium" style={{ color: 'var(--color-text-secondary)' }}>{chord.roman_numeral}</span>
          {context && <span className="text-sm" dir="auto" style={{ color: 'var(--color-neutral)' }}>{context}</span>}
        </div>
        <p className="mt-2 flex items-center gap-2 text-sm flex-wrap">
          <span aria-hidden className="inline-block h-2.5 w-6" style={{ backgroundColor: color }} />
          <FunctionMark fn={fn} size={11} color={color} />
          <span className="font-semibold" style={{ color }}>{fnName}</span>
          {chord.secondary_dominant && <span style={{ color: 'var(--color-text-secondary)' }}>{chord.secondary_dominant}</span>}
          {chord.is_inverted && (
            <span style={{ color: 'var(--color-neutral)' }}>{chord.bass_name} {t.inBass}</span>
          )}
        </p>
        {fnInfo && <p className="text-sm mt-1" style={{ color: 'var(--color-neutral)' }}>{fnInfo.def}</p>}
        <a href={learnAnchor(fn)} className="text-xs underline" style={{ color: 'var(--color-text-secondary)' }} data-testid="chord-learn-more">
          {t.learnMore.replace('{name}', fnName)}
        </a>
        {chord.mode_signature && (
          <p className="text-sm mt-2" data-testid="chord-mode-signature" style={{ color: 'var(--color-text)' }}>
            {t.modeSignatureChord.replace('{mode}', modeName(chord.mode_signature, t))}{' '}
            <a href={modeAnchor(chord.mode_signature)} className="text-xs underline" style={{ color: 'var(--color-text-secondary)' }}>
              {t.learnMore.replace('{name}', modeName(chord.mode_signature, t))}
            </a>
          </p>
        )}
        {chord.deceptive_resolution && (
          <p className="text-sm mt-2" style={{ color: 'var(--color-text-secondary)' }}>{chord.deceptive_resolution}</p>
        )}
        <section aria-label={t.whyHeading} className="mt-3 space-y-2" data-testid="chord-why">
          <p className="text-sm" style={{ color: 'var(--color-text)' }}>{why}</p>
          {plain && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button" className="ui-btn ui-btn-quiet" data-testid="hear-difference"
                onClick={() => playChordsInTurn([chord, plain])}
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden><path d="M8 5v14l11-7z" /></svg>
                {t.hearDifference}: {chord.symbol} → {plain.symbol}
              </button>
              <span className="text-xs" style={{ color: 'var(--color-neutral)' }}>
                {t.hearDifferenceHelp.replace('{chord}', chord.symbol).replace('{plain}', plain.symbol)}
              </span>
            </div>
          )}
        </section>
      </header>

      {(notation.showPiano || notation.showGuitar) && (
        <div className="instruments-strip flex flex-wrap gap-x-6 gap-y-4 items-start">
          {notation.showPiano && (
            <figure className="space-y-1.5 m-0">
              <figcaption className="label">{t.piano}</figcaption>
              <PianoKeyboard
                pitches={chord.pitches}
                root={chord.root}
                bass={chord.bass}
                color={color}
                scalePitches={keyInfo.scale_pitches}
              />
            </figure>
          )}
          {notation.showGuitar && (
            <figure className="space-y-1.5 m-0">
              <figcaption className="label">{t.guitar}</figcaption>
              <GuitarDiagram pitches={chord.pitches} root={chord.root} color={color} symbol={chord.symbol} />
            </figure>
          )}
        </div>
      )}

      {facts.length > 0 && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
          {facts.map(([k, v]) => (
            <div key={k} className="contents">
              <dt style={{ color: 'var(--color-neutral)' }}>{k}</dt>
              <dd className="m-0">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      {chord.interpretations.length > 0 && (
        <section aria-labelledby="interp-heading" className="space-y-1.5">
          <h3 id="interp-heading" className="text-sm font-semibold">{t.interpretations}</h3>
          <ul className="space-y-1.5">
            {interps.map((interp, i) => {
              const picked = interp.type === 'borrowed' && interp.detail === choice;
              return (
                <li key={i} className="grid grid-cols-[2.75rem_1fr] gap-x-2 text-sm">
                  <span className="tabular text-end" style={{ color: 'var(--color-neutral)' }}>
                    {Math.round(interp.confidence * 100)}%
                  </span>
                  <span className="flex flex-wrap items-baseline gap-x-2">
                    <span style={{ color: picked ? 'var(--color-text)' : 'var(--color-text-secondary)' }}>{localizeDetail(interp.detail, language)}</span>
                    {canPick && interp.type === 'borrowed' && (picked ? (
                      <>
                        <span className="font-semibold" style={{ color: 'var(--color-borrowed)' }}>{t.yourPick}</span>
                        <button type="button" className="underline" style={{ color: 'var(--color-neutral)' }}
                          onClick={() => setBorrowedChoice(pickKey, null)}>{t.resetPick}</button>
                      </>
                    ) : (
                      <button type="button" className="underline" style={{ color: 'var(--color-neutral)' }}
                        aria-label={`${t.useThisSource}: ${localizeDetail(interp.detail, language)}`}
                        onClick={() => setBorrowedChoice(pickKey, interp.detail)}>{t.useThisSource}</button>
                    ))}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <div className="pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
        <ChordSubstitutionPanel
          chordSymbol={chord.symbol}
          keyRootName={keyInfo.root_name}
          keyMode={keyInfo.mode}
          prevChord={prevChord}
          nextChord={nextChord}
          onApplySubstitution={onApplySubstitution}
        />
      </div>
    </article>
  );
}
