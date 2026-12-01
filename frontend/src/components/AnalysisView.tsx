import { useState, useEffect, useCallback, useRef } from 'react';
import type { AnalysisResult, LlmAnalysisResult, Section, Key, ChordAnalysis } from '../types';
import { requestLlmAnalysis } from '../api';
import { useSettings } from '../lib/settingsContext';
import { SectionView } from './SectionView';
import { ChordSheetView } from './ChordSheetView';
import { LlmNarrative } from './LlmNarrative';
import { TransposeBar } from './TransposeBar';
import { Fretboard } from './Fretboard';
import { transposeChordSymbol, transposePitch, pitchToName } from '../lib/transpose';
import { Plus, X, Pencil, Sparkles, Guitar } from 'lucide-react';
import { ChordDetailPanel } from './ChordDetailPanel';
import { HarmonyBand } from './HarmonyBand';
import { analyzeSectionChords } from '../api';
import { harmonicFunctions, getChordFunction, countFunctions } from '../lib/chordColor';

const MODE_KEYS = [
  'natural_minor', 'harmonic_minor', 'melodic_minor',
  'dorian', 'phrygian', 'phrygian_dominant', 'major', 'mixolydian',
] as const;

interface Props {
  result: AnalysisResult;
  inputOpen?: boolean;
  onToggleInput?: () => void;
  /** The input workspace, shown under the cover when editing */
  inputSlot?: React.ReactNode;
}

type Selection = { s: number; c: number } | null;

const sectionAnchor = (i: number) => `section-${i + 1}`;

function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(() => typeof window !== 'undefined' && window.matchMedia?.(query).matches);
  useEffect(() => {
    const mq = window.matchMedia?.(query);
    if (!mq) return;
    const on = () => setMatches(mq.matches);
    on();
    mq.addEventListener('change', on);
    return () => mq.removeEventListener('change', on);
  }, [query]);
  return Boolean(matches);
}

/** Apply transposition to all chord data in a section */
function transposeSection(section: Section, semitones: number): Section {
  return {
    ...section,
    chords: section.chords.map(c => transposeChord(c, semitones)),
    bass_line: section.bass_line?.map(bn => ({
      ...bn,
      pitch: transposePitch(bn.pitch, semitones),
      name: pitchToName(transposePitch(bn.pitch, semitones)),
      chord_symbol: transposeChordSymbol(bn.chord_symbol, semitones),
    })),
    chromatic_runs: section.chromatic_runs?.map(cr => ({
      ...cr,
      notes: cr.notes.map(n => {
        const idx = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'].indexOf(n);
        if (idx >= 0) return pitchToName(transposePitch(idx, semitones));
        return n;
      }),
    })),
    patterns: section.patterns,
  };
}

function transposeChord(c: ChordAnalysis, semitones: number): ChordAnalysis {
  return {
    ...c,
    symbol: transposeChordSymbol(c.symbol, semitones),
    root_name: pitchToName(transposePitch(c.root, semitones)),
    root: transposePitch(c.root, semitones),
    bass_name: pitchToName(transposePitch(c.bass, semitones)),
    bass: transposePitch(c.bass, semitones),
    pitches: c.pitches.map(p => transposePitch(p, semitones)),
    common_tones_with_previous: c.common_tones_with_previous.map(n => {
      const idx = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'].indexOf(n);
      if (idx >= 0) return pitchToName(transposePitch(idx, semitones));
      return n;
    }),
    common_tones_with_next: c.common_tones_with_next.map(n => {
      const idx = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'].indexOf(n);
      if (idx >= 0) return pitchToName(transposePitch(idx, semitones));
      return n;
    }),
  };
}

function transposeKey(key: Key | null | undefined, semitones: number): Key | null {
  if (!key) return null;
  return {
    ...key,
    root_name: pitchToName(transposePitch(key.root, semitones)),
    root: transposePitch(key.root, semitones),
    scale_pitches: key.scale_pitches.map(p => transposePitch(p, semitones)),
  };
}

export function AnalysisView({ result, inputOpen = false, onToggleInput, inputSlot }: Props) {
  const { t, anthropicApiKey, openaiApiKey, notation, setNotation } = useSettings();
  const [transposeSemitones, setTransposeSemitones] = useState(0);
  const [sections, setSections] = useState<Section[]>(result.sections || []);
  const [editedSections, setEditedSections] = useState<Set<number>>(new Set());
  const [llmResult, setLlmResult] = useState<LlmAnalysisResult | null>(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [showFretboard, setShowFretboard] = useState(false);
  const [viewMode, setViewMode] = useState<'standard' | 'chord-sheet'>('standard');
  const [selection, setSelection] = useState<Selection>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<number | null>(null);
  const isWide = useMediaQuery('(min-width: 1024px)');
  const sectionsRef = useRef<HTMLDivElement>(null);

  const currentKey = transposeKey(result.key, transposeSemitones);
  const modeLabel = currentKey && (MODE_KEYS as readonly string[]).includes(currentKey.mode)
    ? t[currentKey.mode as typeof MODE_KEYS[number]]
    : currentKey?.mode || '';
  const displaySections =
    transposeSemitones === 0 ? sections : sections.map(s => transposeSection(s, transposeSemitones));

  const selectedChord = selection ? displaySections[selection.s]?.chords[selection.c] ?? null : null;
  const selectedSection = selection ? displaySections[selection.s] : null;

  useEffect(() => {
    const newSections = result.sections || [];
    setSections(newSections);
    setEditedSections(new Set());
    setLlmResult(null);
    setLlmLoading(false);
    setLlmError(null);
    setTransposeSemitones(0);
    setSheetOpen(false);
    const first = newSections.findIndex(s => s.chords.length > 0);
    setSelection(first >= 0 ? { s: first, c: 0 } : null);
    const hasAnyBars = newSections.some(s => s.bars && s.bars.length > 0);
    setViewMode(hasAnyBars ? 'chord-sheet' : 'standard');
  }, [result]);

  // Track which section is in view for the song map
  useEffect(() => {
    const root = sectionsRef.current;
    if (!root) return;
    const els = Array.from(root.querySelectorAll<HTMLElement>('[data-section-index]'));
    const io = new IntersectionObserver(entries => {
      const visible = entries.filter(e => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) setActiveSection(Number((visible[0].target as HTMLElement).dataset.sectionIndex));
    }, { rootMargin: '-80px 0px -60% 0px' });
    els.forEach(el => io.observe(el));
    return () => io.disconnect();
  }, [displaySections.length, viewMode]);

  function selectChord(s: number, c: number | null) {
    setSelection(c === null ? null : { s, c });
    setApplyError(null);
    if (c !== null && !isWide) setSheetOpen(true);
  }

  function jumpTo(i: number) {
    document.getElementById(sectionAnchor(i))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function handleSectionUpdate(index: number, updated: Section) {
    setSections(prev => {
      const next = [...prev];
      next[index] = transposeSection(updated, -transposeSemitones);
      return next;
    });
    setEditedSections(prev => new Set(prev).add(index));
  }

  async function applySubstitution(newChord: string) {
    if (!selection || !selectedSection || !currentKey) return;
    const symbols = selectedSection.chords.map(c => c.symbol);
    symbols[selection.c] = newChord;
    setApplying(true);
    setApplyError(null);
    try {
      const updated = await analyzeSectionChords(selectedSection.name, symbols, currentKey.root_name, currentKey.mode);
      updated.lines = selectedSection.lines || [];
      handleSectionUpdate(selection.s, updated);
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : 'Could not apply the substitution');
    } finally {
      setApplying(false);
    }
  }

  function handleAddSection() {
    const name = prompt('Section name:', 'Verse');
    if (!name) return;
    setSections(prev => [...prev, { name, chords: [], bars: [], bass_line: [], chromatic_runs: [], patterns: [], lines: [] }]);
  }

  const handleTranspose = useCallback((semitones: number) => {
    setTransposeSemitones(prev => ((prev + semitones) % 12 + 12) % 12);
  }, []);

  const hasApiKey = Boolean(anthropicApiKey || openaiApiKey);

  async function handleLlmAnalysis() {
    setLlmLoading(true);
    setLlmError(null);
    try {
      const res = await requestLlmAnalysis(result, {
        anthropicApiKey: anthropicApiKey || undefined,
        openaiApiKey: openaiApiKey || undefined,
      });
      setLlmResult(res);
    } catch (err) {
      setLlmError(err instanceof Error ? err.message : 'LLM analysis failed');
    } finally {
      setLlmLoading(false);
    }
  }

  const counts = countFunctions(displaySections);
  const totalChords = displaySections.reduce((n, s) => n + s.chords.length, 0);
  const functions = harmonicFunctions(t);
  const isHebrewTitle = /[֐-׿]/.test(result.title || '');

  const inspector = selectedChord && currentKey ? (
    <>
      <ChordDetailPanel
        key={`${selection?.s}-${selection?.c}-${selectedChord.symbol}`}
        chord={selectedChord}
        keyInfo={currentKey}
        context={selectedSection?.name}
        prevChord={selection && selection.c > 0 ? selectedSection?.chords[selection.c - 1].symbol : undefined}
        nextChord={selection && selectedSection && selection.c < selectedSection.chords.length - 1 ? selectedSection.chords[selection.c + 1].symbol : undefined}
        onApplySubstitution={applySubstitution}
      />
      {applying && <p className="text-sm mt-3" aria-live="polite" style={{ color: 'var(--color-neutral)' }}>{t.applyingSubstitution}</p>}
      {applyError && <p role="alert" className="text-sm mt-3" style={{ color: 'var(--color-diminished)' }}>{applyError}</p>}
    </>
  ) : (
    <p className="text-sm" style={{ color: 'var(--color-neutral)' }}>{t.inspectorEmpty}</p>
  );

  return (
    <div>
      {/* ── Cover: title, key, and the whole song as a stripe band ── */}
      <section className="cover" aria-labelledby="song-title">
        <div className="mx-auto max-w-[76rem] px-4 sm:px-6 pt-6 sm:pt-8 pb-8">
          <div className="flex items-end justify-between gap-x-10 gap-y-5 flex-wrap">
            <div className="min-w-0">
              <h1
                id="song-title"
                className="display text-[3.75rem] sm:text-[5.5rem] lg:text-[6rem] break-words"
                dir="auto"
                lang={isHebrewTitle ? 'he' : undefined}
              >
                {result.title || t.untitled}
              </h1>
              {result.artist && (
                <p className="mt-2 text-lg" dir="auto" style={{ color: 'var(--color-on-cover-muted)' }}>{result.artist}</p>
              )}
            </div>
            <dl className="flex items-end gap-8 shrink-0">
              <div>
                <dt className="text-sm" style={{ color: 'var(--color-on-cover-muted)' }}>{t.key}</dt>
                <dd className="display text-[2.75rem] m-0 mt-1 whitespace-nowrap">
                  {currentKey ? `${currentKey.root_name} ${modeLabel}` : 'Unknown'}
                </dd>
              </div>
              <div className="hidden sm:block">
                <dt className="text-sm" style={{ color: 'var(--color-on-cover-muted)' }}>{t.chordsCol}</dt>
                <dd className="display text-[2.75rem] m-0 mt-1 tabular">{totalChords}</dd>
              </div>
            </dl>
          </div>

          <div className="mt-7 h-12 sm:h-14 ribbon-in">
            <HarmonyBand sections={displaySections} onJump={jumpTo} label={t.harmonyMap} />
          </div>

          <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-1.5 text-sm" aria-label={t.harmonyCol}>
            {functions.map(f => (
              <li key={f.id} className="inline-flex items-center gap-2">
                <span aria-hidden className="inline-block h-2.5 w-5" style={{ backgroundColor: `var(--stripe-${f.id === 'secondary_dominant' ? 'secondary-dom' : f.id})` }} />
                <span>{f.name}</span>
                <span className="tabular" style={{ color: 'var(--color-on-cover-muted)' }}>{counts[f.id]}</span>
              </li>
            ))}
            {counts.other > 0 && (
              <li className="inline-flex items-center gap-2">
                <span aria-hidden className="inline-block h-2.5 w-5" style={{ backgroundColor: 'var(--stripe-other)' }} />
                <span>{t.otherNonDiatonic}</span>
                <span className="tabular" style={{ color: 'var(--color-on-cover-muted)' }}>{counts.other}</span>
              </li>
            )}
          </ul>
        </div>
      </section>

      {/* ── Toolbar ── */}
      <div className="border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
        <div className="mx-auto max-w-[76rem] px-4 sm:px-6 py-2.5 flex items-center gap-x-4 gap-y-2 flex-wrap">
          {currentKey && <TransposeBar currentKey={currentKey} onTranspose={handleTranspose} />}
          <div className="seg" role="group" aria-label="View">
            <button type="button" aria-pressed={viewMode === 'standard'} onClick={() => setViewMode('standard')}>{t.analysisViewLabel}</button>
            <button type="button" aria-pressed={viewMode === 'chord-sheet'} onClick={() => setViewMode('chord-sheet')}>{t.sheetView}</button>
          </div>
          <div className="flex items-center gap-1" role="group" aria-label={t.show}>
            <span className="text-sm me-1" style={{ color: 'var(--color-neutral)' }}>{t.show}</span>
            {([['showStaff', t.viewStaff], ['showPiano', t.viewPiano], ['showGuitar', t.viewGuitar]] as const).map(([k, label]) => (
              <button key={k} type="button" className="btn btn-quiet" aria-pressed={notation[k]} onClick={() => setNotation({ [k]: !notation[k] })}>
                {label}
              </button>
            ))}
            <button type="button" className="btn btn-quiet" aria-pressed={showFretboard} onClick={() => setShowFretboard(v => !v)}>
              <Guitar size={15} aria-hidden /> {t.fretboard}
            </button>
          </div>
          <div className="flex items-center gap-1 ms-auto">
            <button
              type="button"
              className="btn btn-quiet"
              onClick={handleLlmAnalysis}
              disabled={llmLoading || !hasApiKey}
              title={!hasApiKey ? t.aiNeedsKey : undefined}
            >
              <Sparkles size={15} aria-hidden /> {llmLoading ? t.generating : t.aiNarrative}
            </button>
            {onToggleInput && (
              <button type="button" className="btn" aria-expanded={inputOpen} onClick={onToggleInput}>
                <Pencil size={15} aria-hidden /> {t.editInput}
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-[76rem] px-4 sm:px-6">
        {inputSlot && inputOpen && <div className="pt-6">{inputSlot}</div>}
        {inputSlot && !inputOpen && <div hidden>{inputSlot}</div>}

        {llmError && (
          <p role="alert" className="mt-4 text-sm" style={{ color: 'var(--color-diminished)' }}>
            Couldn’t write the narrative: {llmError}
          </p>
        )}
        {llmResult && <div className="mt-6"><LlmNarrative result={llmResult} /></div>}

        {showFretboard && (
          <section className="mt-6" aria-label={t.fretboardExplorer}>
            <div className="flex items-center justify-between mb-3 gap-3">
              <h2 className="text-base font-semibold">
                {t.fretboardExplorer}
                {selectedChord && <span style={{ color: 'var(--color-neutral)' }}> {selectedChord.symbol}</span>}
              </h2>
              {selectedChord && (
                <button type="button" onClick={() => setSelection(null)} className="btn btn-quiet">{t.showScaleOnly}</button>
              )}
            </div>
            <div className="overflow-x-auto">
              <Fretboard
                scalePitches={currentKey?.scale_pitches || []}
                chordPitches={selectedChord?.pitches}
                root={currentKey?.root || 0}
                chordRoot={selectedChord?.root}
              />
            </div>
          </section>
        )}

        <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-12 xl:grid-cols-[minmax(0,1fr)_24rem]">
          <div ref={sectionsRef} className="min-w-0">
            {/* Tracklist: every section at a glance */}
            {displaySections.length > 1 && (
              <section className="pt-8 pb-2" aria-labelledby="tracklist-title">
                <h2 id="tracklist-title" className="text-base font-semibold mb-3">{t.songSections}</h2>
                <table className="tracklist">
                  <thead>
                    <tr>
                      <th scope="col" className="num w-8">#</th>
                      <th scope="col">{t.sectionCol}</th>
                      <th scope="col" className="num">{t.chordsCol}</th>
                      <th scope="col" className="hidden sm:table-cell">{t.harmonyCol}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {displaySections.map((s, i) => {
                      const colored = s.chords.filter(c => getChordFunction(c) !== 'diatonic');
                      return (
                        <tr key={i}>
                          <td className="num" style={{ color: 'var(--color-neutral)' }}>{i + 1}</td>
                          <td>
                            <a
                              href={`#${sectionAnchor(i)}`}
                              onClick={e => { e.preventDefault(); jumpTo(i); }}
                              className="font-medium"
                              style={{ color: 'var(--color-text)' }}
                              dir="auto"
                            >
                              {s.name}
                            </a>
                            {editedSections.has(i) && <span className="text-sm" style={{ color: 'var(--color-neutral)' }}> ({t.edited})</span>}
                          </td>
                          <td className="num">{s.chords.length}</td>
                          <td className="hidden sm:table-cell" dir="ltr">
                            <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                              {colored.length === 0
                                ? <span className="font-normal" style={{ color: 'var(--color-neutral)' }}>{t.diatonic}</span>
                                : colored.slice(0, 6).map((c, ci) => (
                                  <span key={ci} style={{ color: `var(--color-${({ secondary_dominant: 'secondary-dom', borrowed: 'borrowed', diminished: 'diminished', deceptive: 'deceptive', other: 'neutral', diatonic: 'diatonic' } as const)[getChordFunction(c)]})` }}>
                                    {c.symbol}
                                  </span>
                                ))}
                              {colored.length > 6 && <span className="font-normal" style={{ color: 'var(--color-neutral)' }}>+{colored.length - 6}</span>}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </section>
            )}

            {displaySections.map((section, i) => (
              <div key={i} data-section-index={i}>
                {viewMode === 'chord-sheet' ? (
                  <div id={sectionAnchor(i)} className="scroll-mt-20 py-8 border-t" style={{ borderColor: 'var(--color-border)' }}>
                    <ChordSheetView
                      section={section}
                      onChordSelect={(chord) => selectChord(i, section.chords.indexOf(chord) >= 0 ? section.chords.indexOf(chord) : section.chords.findIndex(c => c.symbol === chord.symbol))}
                      selectedChord={selection?.s === i ? selectedChord : null}
                      onSectionUpdate={(updated) => handleSectionUpdate(i, updated)}
                    />
                  </div>
                ) : (
                  <SectionView
                    anchorId={sectionAnchor(i)}
                    section={section}
                    keyInfo={currentKey}
                    isEdited={editedSections.has(i)}
                    onSectionUpdate={(updated) => handleSectionUpdate(i, updated)}
                    selectedIndex={selection?.s === i ? selection.c : null}
                    onSelectChord={(c) => selectChord(i, c)}
                  />
                )}
              </div>
            ))}

            {viewMode === 'chord-sheet' && (
              <button type="button" className="btn w-full my-6" style={{ borderStyle: 'dashed', minHeight: '3rem' }} onClick={handleAddSection}>
                <Plus size={16} aria-hidden /> {t.addSection}
              </button>
            )}
          </div>

          {/* Inspector: one place for the selected chord (desktop) */}
          {isWide && (
            <aside aria-label={selectedChord ? selectedChord.symbol : t.inspectorEmpty} className="pt-8">
              <div className="sticky top-20 max-h-[calc(100vh-6rem)] overflow-y-auto pb-8 pe-1">
                {inspector}
              </div>
            </aside>
          )}
        </div>
      </div>

      {/* Song map: the stripe band as a spine down the page edge */}
      <div
        className="hidden min-[1400px]:block fixed z-30 top-24 bottom-10 w-3"
        style={{ insetInlineStart: 'max(1rem, calc((100vw - 76rem) / 2 - 3rem))' }}
      >
        <div className="cover h-full p-[3px] rounded-[3px]">
          <HarmonyBand sections={displaySections} orientation="vertical" activeSection={activeSection} onJump={jumpTo} label={t.spineLabel} />
        </div>
      </div>

      {/* Inspector as a bottom sheet (narrow screens) */}
      {!isWide && sheetOpen && selectedChord && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label={selectedChord.symbol}
          className="pop sheet-in fixed inset-x-2 bottom-2 z-50 max-h-[72vh] overflow-y-auto p-5"
        >
          <button
            type="button"
            className="btn btn-quiet btn-square absolute top-3"
            style={{ insetInlineEnd: '0.75rem' }}
            onClick={() => setSheetOpen(false)}
            aria-label={t.close}
          >
            <X size={18} aria-hidden />
          </button>
          {inspector}
        </div>
      )}
    </div>
  );
}
