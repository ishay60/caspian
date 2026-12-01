import { useState } from 'react';
import { Play, Repeat, Pencil, ChevronRight } from 'lucide-react';
import type { Section, Key, ChordAnalysis } from '../types';
import { useSettings } from '../lib/settingsContext';
import { analyzeSectionChords } from '../api';
import { ChordBadge } from './ChordBadge';
import { EditableChordBadge } from './EditableChordBadge';
import { BassLine } from './BassLine';
import { getChordColor } from '../lib/chordColor';
import { InterpretationPanel } from './InterpretationPanel';
import { StaffNotation } from './StaffNotation';
import { ChordPlayer } from './ChordPlayer';
import { PracticeMode } from './PracticeMode';

interface Props {
  section: Section;
  keyInfo: Key | null;
  isEdited?: boolean;
  onSectionUpdate?: (updated: Section) => void;
  /** Index of the selected chord in this section, or null */
  selectedIndex?: number | null;
  onSelectChord?: (index: number | null) => void;
  /** Older callers: receives the chord object */
  onChordSelect?: (chord: ChordAnalysis | null) => void;
  /** DOM id used by the tracklist and spine to jump here */
  anchorId?: string;
}

export function SectionView({
  section, keyInfo, isEdited, onSectionUpdate, selectedIndex = null, onSelectChord, onChordSelect, anchorId,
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
  const hasAnalysisDetails = nonDiatonic.length > 0 || deceptive.length > 0 || (section.chromatic_runs?.length ?? 0) > 0;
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
        keyInfo?.root_name || 'C',
        keyInfo?.mode || 'major',
      );
      updated.lines = section.lines || [];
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
      aria-label="Insert chord here"
      title="Insert chord here"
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
            {section.name}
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
                    keyRootName: keyInfo?.root_name || 'C',
                    keyMode: keyInfo?.mode || 'major',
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
              onChordHighlight={(idx) => { if (idx !== null) select(idx); }}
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
                keyInfo={keyInfo}
                selectedIndex={selectedIndex}
                onSelect={(i) => select(selectedIndex === i ? null : i)}
              />
            </div>
          )}

          {/* Chord-over-lyrics (lead sheet) */}
          {section.lines && section.lines.length > 0 && (() => {
            const chordLookup = new Map<string, ChordAnalysis>();
            for (const ca of section.chords) chordLookup.set(ca.symbol, ca);
            return (
              <div
                className="lead-sheet overflow-x-auto py-1"
                style={{ display: 'flex', flexDirection: 'column', alignItems: dir === 'rtl' ? 'flex-end' : 'flex-start' }}
              >
                {section.lines.map((line, lineIdx) => {
                  const chordSpans: React.ReactNode[] = [];
                  let prevEnd = 0;
                  for (let ci = 0; ci < line.chords.length; ci++) {
                    const [col, sym] = line.chords[ci];
                    const ca = chordLookup.get(sym);
                    const color = ca ? getChordColor(ca) : 'var(--color-neutral)';
                    if (col > prevEnd) chordSpans.push(' '.repeat(col - prevEnd));
                    chordSpans.push(<span key={`ch-${ci}`} style={{ color, fontWeight: 700 }}>{sym}</span>);
                    prevEnd = col + sym.length;
                  }
                  return (
                    <div
                      key={lineIdx}
                      className="mb-2.5"
                      style={{ direction: 'ltr', unicodeBidi: 'bidi-override', width: 'fit-content' }}
                    >
                      <div style={{ whiteSpace: 'pre', lineHeight: 1.5 }}>{chordSpans}</div>
                      {line.lyrics.trim() && (
                        <div style={{ whiteSpace: 'pre', lineHeight: 1.5, color: 'var(--color-text-secondary)' }}>
                          {line.lyrics}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            );
          })()}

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
                        {nonDiatonic.map((chord, i) => <InterpretationPanel key={i} chord={chord} />)}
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
