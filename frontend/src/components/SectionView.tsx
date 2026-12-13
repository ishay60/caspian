import { useState } from 'react';
import { Play, Repeat, Pencil, ChevronRight } from 'lucide-react';
import type { Section, Key, ChordAnalysis } from '../types';
import { useSettings } from '../lib/settingsContext';
import { sectionHeading } from '../lib/sectionName';
import { analyzeSectionChords } from '../api';
import { ChordBadge } from './ChordBadge';
import { EditableChordBadge } from './EditableChordBadge';
import { BassLine } from './BassLine';
import { InterpretationPanel } from './InterpretationPanel';
import { StaffNotation } from './StaffNotation';
import { ChordPlayer } from './ChordPlayer';
import { PracticeMode } from './PracticeMode';
import { LeadSheetLine } from './PlayView';
import { SectionKeyLine, SectionModeLine, SectionTheoryDetails } from './SectionTheory';
import { SectionKeyAreas } from './KeyCycle';

interface Props {
  section: Section;
  keyInfo: Key | null;
  isEdited?: boolean;
  onSectionUpdate?: (updated: Section) => void;
  /** Index of the selected chord in this section, or null */
  selectedIndex?: number | null;
  onSelectChord?: (index: number | null) => void;
  /** The player moved to this chord. Marks it without opening the chord window. */
  onPlaybackChord?: (index: number) => void;
  /** Older callers: receives the chord object */
  onChordSelect?: (chord: ChordAnalysis | null) => void;
  /** DOM id used by the tracklist and spine to jump here */
  anchorId?: string;
  /** The heading, when the parent numbers untitled sections */
  heading?: string;
}

export function SectionView({
  section, keyInfo, isEdited, onSectionUpdate, selectedIndex = null, onSelectChord, onPlaybackChord, onChordSelect, anchorId, heading,
}: Props) {
  const { notation, t, dir } = useSettings();
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editableSymbols, setEditableSymbols] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showPlayer, setShowPlayer] = useState(false);
  const [showPractice, setShowPractice] = useState(false);

  const nonDiatonic = section.chords.filter(c => !c.is_diatonic);
  const deceptive = section.chords.filter(c => c.deceptive_resolution);
  const hasAnalysisDetails = nonDiatonic.length > 0 || deceptive.length > 0 || (section.chromatic_runs?.length ?? 0) > 0
    || (section.line_cliches?.length ?? 0) > 0 || (section.cadences?.length ?? 0) > 0;
  // A section that modulated is numbered (and edited) in its own key.
  const sectionKey = section.key ?? keyInfo;
  const barCount = section.bars?.length ?? 0;

  function select(i: number | null) {
    onSelectChord?.(i);
    onChordSelect?.(i !== null ? section.chords[i] : null);
  }

  function enterEditMode() {
    setEditableSymbols(section.chords.map(c => c.symbol));
    setError(null);
    setEditMode(true);
  }

  function cancelEdit() {
    setEditMode(false);
    setEditableSymbols([]);
    setError(null);
  }

  function updateSymbol(index: number, newSymbol: string) {
    setEditableSymbols(prev => {
      const next = [...prev];
      next[index] = newSymbol;
      return next;
    });
  }

  function deleteSymbol(index: number) {
    setEditableSymbols(prev => prev.filter((_, i) => i !== index));
  }

  function insertSymbol(afterIndex: number) {
    setEditableSymbols(prev => {
      const next = [...prev];
      next.splice(afterIndex + 1, 0, 'C');
      return next;
    });
  }

  async function applyEdit() {
    if (!onSectionUpdate) return;
    setLoading(true);
    setError(null);
    try {
      const updated = await analyzeSectionChords(
        section.name,
        editableSymbols,
        sectionKey?.root_name || 'C',
        sectionKey?.mode || 'major',
      );
      updated.lines = section.lines || [];
      updated.key_change = section.key_change;
      onSectionUpdate(updated);
      setEditMode(false);
      setEditableSymbols([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed');
    } finally {
      setLoading(false);
    }
  }

  const insertButton = (after: number) => (
    <button
      type="button"
      onClick={() => insertSymbol(after)}
      className="ui-btn ui-btn-quiet ui-btn-square"
      style={{ width: '1.75rem', minHeight: '1.75rem', fontSize: '1rem' }}
      aria-label={t.insertChordHere}
      title={t.insertChordHere}
    >
      +
    </button>
  );

  return (
    <section
      id={anchorId}
      aria-labelledby={anchorId ? `${anchorId}-title` : undefined}
      className="scroll-mt-20 py-8 border-t"
      style={{ borderColor: 'var(--color-border)' }}
    >
      <header className="flex items-center justify-between gap-3 flex-wrap mb-5">
        <div className="flex items-center gap-3 min-w-0">
          <h2 id={anchorId ? `${anchorId}-title` : undefined} className="rehearsal" dir="auto">
            {heading || sectionHeading(section.name, t) || t.part + ' 1'}
          </h2>
          <span className="text-sm tabular" style={{ color: 'var(--color-neutral)' }}>
            {barCount > 0 && <>{barCount} {t.barsCol.toLowerCase()}, </>}
            {section.chords.length} {t.chords}
          </span>
          {isEdited && (
            <span className="text-sm font-medium" style={{ color: 'var(--color-text-secondary)' }}>({t.edited})</span>
          )}
        </div>
        {!editMode && (
          <div className="flex items-center gap-1">
            {section.chords.length > 0 && (
              <>
                <button
                  type="button"
                  className="ui-btn ui-btn-quiet"
                  aria-pressed={showPlayer}
                  onClick={() => { setShowPlayer(!showPlayer); if (!showPlayer) setShowPractice(false); }}
                >
                  <Play size={15} aria-hidden /> {t.play}
                </button>
                <button
                  type="button"
                  className="ui-btn ui-btn-quiet"
                  aria-pressed={showPractice}
                  onClick={() => { setShowPractice(!showPractice); if (!showPractice) setShowPlayer(false); }}
                >
                  <Repeat size={15} aria-hidden /> {t.practice}
                </button>
              </>
            )}
            {onSectionUpdate && (
              <button type="button" className="ui-btn ui-btn-quiet" onClick={enterEditMode}>
                <Pencil size={15} aria-hidden /> {t.editChords}
              </button>
            )}
          </div>
        )}
      </header>

      <div className="-mt-3 mb-5">
        <SectionKeyLine section={section} songKeyRoot={keyInfo?.root} songKeyMode={keyInfo?.mode} />
        <SectionModeLine section={section} />
        <SectionKeyAreas section={section} />
      </div>

      {editMode ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-1" dir="ltr">
            {insertButton(-1)}
            {editableSymbols.map((sym, i) => (
              <div key={i} className="flex items-center gap-1">
                <EditableChordBadge
                  symbol={sym}
                  onChange={(newSym) => updateSymbol(i, newSym)}
                  onDelete={() => deleteSymbol(i)}
                  completionContext={{
                    keyRootName: sectionKey?.root_name || 'C',
                    keyMode: sectionKey?.mode || 'major',
                    prevChord: editableSymbols[i - 1],
                    nextChord: editableSymbols[i + 1],
                  }}
                />
                {insertButton(i)}
              </div>
            ))}
          </div>
          {error && (
            <p role="alert" className="text-sm" style={{ color: 'var(--color-diminished)' }}>
              Couldn’t re-analyze these chords: {error}
            </p>
          )}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={applyEdit}
              disabled={loading || editableSymbols.length === 0}
              className="ui-btn ui-btn-primary"
            >
              {loading ? t.analyzing : t.apply}
            </button>
            <button type="button" onClick={cancelEdit} disabled={loading} className="ui-btn">
              {t.cancel}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {showPlayer && section.chords.length > 0 && (
            <ChordPlayer
              chords={section.chords}
              bars={section.bars}
              onChordHighlight={(idx) => { if (idx !== null) (onPlaybackChord ?? select)(idx); }}
            />
          )}

          {showPractice && section.chords.length > 0 && (
            <PracticeMode chords={section.chords} bars={section.bars} sectionName={section.name} />
          )}

          {/* Chord row: the primary way to pick a chord */}
          {section.chords.length > 0 && (
            <div className="flex flex-wrap items-center gap-0.5 -mx-1" dir="ltr" role="group" aria-label={`${section.name} ${t.chords}`}>
              {section.chords.map((chord, i) => (
                <ChordBadge
                  key={i}
                  chord={chord}
                  selected={selectedIndex === i}
                  onClick={() => select(selectedIndex === i ? null : i)}
                />
              ))}
            </div>
          )}

          {notation.showStaff && keyInfo && section.chords.length > 0 && (
            <div className="overflow-x-auto">
              <StaffNotation
                chords={section.chords}
                keyInfo={sectionKey!}
                selectedIndex={selectedIndex}
                onSelect={(i) => select(selectedIndex === i ? null : i)}
              />
            </div>
          )}

          {/* Chord-over-lyrics (lead sheet) */}
          {section.lines && section.lines.length > 0 && (
            <div className="lead-sheet py-1 space-y-2.5">
              {section.lines.map((line, lineIdx) => (
                <LeadSheetLine key={lineIdx} line={line} chords={section.chords} size="compact" />
              ))}
            </div>
          )}

          {section.bass_line && section.bass_line.length > 0 && (
            <BassLine bassLine={section.bass_line} chromaticRuns={section.chromatic_runs || []} />
          )}

          {hasAnalysisDetails && (
            <div>
              <button
                type="button"
                onClick={() => setShowAnalysis(!showAnalysis)}
                aria-expanded={showAnalysis}
                className="ui-btn ui-btn-quiet -mx-2"
              >
                <ChevronRight
                  size={16}
                  aria-hidden
                  style={{ transform: showAnalysis ? 'rotate(90deg)' : dir === 'rtl' ? 'rotate(180deg)' : 'none', transition: 'transform 160ms ease' }}
                />
                {t.analysisDetails}
              </button>

              {showAnalysis && (
                <div className="mt-3 space-y-5">
                  {nonDiatonic.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold mb-2">{t.nonDiatonicEvents}</h3>
                      <div className="space-y-2">
                        {nonDiatonic.map((chord, i) => <InterpretationPanel key={i} chord={chord} keyInfo={sectionKey} />)}
                      </div>
                    </div>
                  )}
                  {deceptive.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold mb-1.5">{t.deceptiveResolutions}</h3>
                      {deceptive.map((chord, i) => (
                        <p key={i} className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                          {chord.deceptive_resolution}
                        </p>
                      ))}
                    </div>
                  )}
                  <SectionTheoryDetails section={section} />
                  {section.chromatic_runs && section.chromatic_runs.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold mb-1.5">{t.chromaticMotion}</h3>
                      {section.chromatic_runs.map((run, i) => (
                        <p key={i} className="text-sm" style={{ color: 'var(--color-text-secondary)' }} dir="ltr">
                          <span className="capitalize font-medium" style={{ color: 'var(--color-text)' }}>{run.direction}</span>
                          {' '}{run.length === 2 ? t.pair : t.run}: {run.notes.join(' – ')}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
