import { useState, useEffect, useCallback, useRef } from 'react';
import type { AnalysisResult, LlmAnalysisResult, Section, Key, ChordAnalysis, TabStaff } from '../types';
import { requestLlmAnalysis, getLlmStatus, LlmError } from '../api';
import { useSettings } from '../lib/settingsContext';
import { SectionView } from './SectionView';
import { sectionHeadings } from '../lib/sectionName';
import { PlayView } from './PlayView';
import { SongChords } from './SongChords';
import { TeacherNotes } from './TeacherNotes';
import { ScrollToolbox } from './ScrollToolbox';
import { usePlayTextScale } from '../hooks/useAutoScroll';
import { LlmNarrative } from './LlmNarrative';
import { TransposeBar } from './TransposeBar';
import { simplifyChanges, simplifySection, type SimplifyReason } from '../lib/simplifyChords';
import { suggestCapo } from '../lib/smartCapo';
import { Fretboard } from './Fretboard';
import { transposeChordSymbol, transposePitch, pitchToName, keyRootName, keyUsesFlats } from '../lib/transpose';
import { Pencil, FilePen, Sparkles, ChevronDown, Check, Eye } from 'lucide-react';
import { ChordDetailPanel } from './ChordDetailPanel';
import { BottomSheet } from './BottomSheet';
import { TabNotes } from './TabNotes';
import { HarmonyBand } from './HarmonyBand';
import { FunctionMark } from './FunctionMark';
import { ColourKey } from './ColourKey';
import { usePopover } from '../lib/usePopover';
import { modeAnchor, modeText, transposeMode } from '../lib/modes';
import { analyzeSectionChords } from '../api';
import { harmonicFunctions, getChordFunction, countFunctions, FUNCTION_VAR } from '../lib/chordColor';

const MODE_KEYS = [
  'natural_minor', 'harmonic_minor', 'melodic_minor',
  'dorian', 'phrygian', 'phrygian_dominant', 'major', 'mixolydian',
] as const;

interface Props {
  result: AnalysisResult;
  inputOpen?: boolean;
  onToggleInput?: () => void;
  /** A fetched sheet: open its text in the paste box to correct it. */
  onEditSheet?: () => void;
  /** Put an edited tab staff back into the song's text and analyze it again. */
  onEditStaff?: (lines: string[], text: string) => void;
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
export function transposeSection(section: Section, semitones: number, songFlats?: boolean): Section {
  if (semitones === 0) return section;
  // Spell the moved chords for the key they land in: Bb in F major, A# in B major.
  const flats = section.key
    ? keyUsesFlats(section.key.root + semitones, section.key.mode)
    : Boolean(songFlats);
  const sym = (s: string) => transposeChordSymbol(s, semitones, flats);
  const name = (p: number) => pitchToName(transposePitch(p, semitones), flats);
  return {
    ...section,
    chords: section.chords.map(c => transposeChord(c, semitones, flats)),
    lines: section.lines?.map(l => ({ ...l, chords: l.chords.map(([col, sym_]) => [col, sym(sym_)] as [number, string]) })),
    bass_line: section.bass_line?.map(bn => ({
      ...bn,
      pitch: transposePitch(bn.pitch, semitones),
      name: name(bn.pitch),
      chord_symbol: sym(bn.chord_symbol),
    })),
    chromatic_runs: section.chromatic_runs?.map(cr => ({
      ...cr,
      notes: cr.notes.map(n => {
        const idx = noteIndex(n);
        return idx >= 0 ? name(idx) : n;
      }),
    })),
    patterns: section.patterns,
    key: section.key ? transposeKey(section.key, semitones) : section.key,
    mode: transposeMode(section.mode, semitones, flats),
    key_change: section.key_change && {
      ...section.key_change,
      from_key: transposeKey(section.key_change.from_key, semitones)!,
      to_key: transposeKey(section.key_change.to_key, semitones)!,
      pivot_symbol: section.key_change.pivot_symbol && sym(section.key_change.pivot_symbol),
    },
    key_areas: section.key_areas?.map(a => ({ ...a, key: transposeKey(a.key, semitones)! })),
    key_cycle: section.key_cycle && {
      ...section.key_cycle,
      keys: section.key_cycle.keys.map(n => sym(n)),
      start_root: transposePitch(section.key_cycle.start_root, semitones),
    },
    line_cliches: section.line_cliches?.map(lc => ({
      ...lc,
      notes: lc.notes.map(n => sym(n)),
      held_tones: lc.held_tones.map(n => sym(n)),
      chord_symbols: lc.chord_symbols.map(s => sym(s)),
    })),
  };
}

/** The pitch class of a note name, sharp or flat ("Bb" and "A#" are 10), or -1. */
function noteIndex(n: string): number {
  const sharp = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'].indexOf(n);
  return sharp >= 0 ? sharp : ['C','Db','D','Eb','E','F','Gb','G','Ab','A','Bb','B'].indexOf(n);
}

function transposeChord(c: ChordAnalysis, semitones: number, flats: boolean): ChordAnalysis {
  return {
    ...c,
    symbol: transposeChordSymbol(c.symbol, semitones, flats),
    root_name: pitchToName(transposePitch(c.root, semitones), flats),
    root: transposePitch(c.root, semitones),
    bass_name: pitchToName(transposePitch(c.bass, semitones), flats),
    bass: transposePitch(c.bass, semitones),
    pitches: c.pitches.map(p => transposePitch(p, semitones)),
    local_key: c.local_key ? transposeKey(c.local_key, semitones) : c.local_key,
    common_tones_with_previous: c.common_tones_with_previous.map(n => {
      const idx = noteIndex(n);
      return idx >= 0 ? pitchToName(transposePitch(idx, semitones), flats) : n;
    }),
    common_tones_with_next: c.common_tones_with_next.map(n => {
      const idx = noteIndex(n);
      return idx >= 0 ? pitchToName(transposePitch(idx, semitones), flats) : n;
    }),
  };
}

function transposeKey(key: Key | null | undefined, semitones: number): Key | null {
  if (!key) return null;
  if (semitones === 0) return key;  // keep the sheet's own spelling (Ab, not G#)
  return {
    ...key,
    root_name: keyRootName(key.root + semitones, key.mode),
    root: transposePitch(key.root, semitones),
    scale_pitches: key.scale_pitches.map(p => transposePitch(p, semitones)),
  };
}

export function AnalysisView({ result, inputOpen = false, onToggleInput, onEditSheet, onEditStaff, inputSlot }: Props) {
  const { t, anthropicApiKey, openaiApiKey } = useSettings();
  const [transposeSemitones, setTransposeSemitones] = useState(0);
  // Capo frets the user added with the smart-capo suggestion (on top of the sheet's own capo).
  const [userCapo, setUserCapo] = useState(0);
  // Simplify chords by function (D#dim -> B7), showing what each change loses.
  const [simplify, setSimplify] = useState(false);
  const [sections, setSections] = useState<Section[]>(result.sections || []);
  const [editedSections, setEditedSections] = useState<Set<number>>(new Set());
  const [llmResult, setLlmResult] = useState<LlmAnalysisResult | null>(null);
  const [llmLoading, setLlmLoading] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [showFretboard, setShowFretboard] = useState(false);
  const [viewMode, setViewMode] = useState<'play' | 'standard'>('play');
  const playText = usePlayTextScale();
  // Height of the sticky colour key, so the inspector sticks just below it.
  const colourKeyRef = useRef<HTMLDivElement>(null);
  const [colourKeyHeight, setColourKeyHeight] = useState(0);
  useEffect(() => {
    const el = colourKeyRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(() => setColourKeyHeight(el.offsetHeight));
    ro.observe(el);
    setColourKeyHeight(el.offsetHeight);
    return () => ro.disconnect();
  });
  const [selection, setSelection] = useState<Selection>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<number | null>(null);
  const isWide = useMediaQuery('(min-width: 1024px)');
  const sectionsRef = useRef<HTMLDivElement>(null);
  const coverBandRef = useRef<HTMLDivElement>(null);
  const [coverBandVisible, setCoverBandVisible] = useState(true);

  // Show the compact song map only once the cover's band has scrolled away
  useEffect(() => {
    const el = coverBandRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setCoverBandVisible(e.isIntersecting), { rootMargin: '-56px 0px 0px 0px' });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const currentKey = transposeKey(result.key, transposeSemitones);
  const modeLabel = currentKey && (MODE_KEYS as readonly string[]).includes(currentKey.mode)
    ? t[currentKey.mode as typeof MODE_KEYS[number]]
    : currentKey?.mode || '';
  const tabOnly = (result.tabs?.length ?? 0) > 0 && (result.sections ?? []).every(s => s.chords.length === 0);
  // A fetched sheet's tablature sits in its section; a pasted tab goes under the song.
  const tabsBySection: TabStaff[][] = [];
  const looseTabs: TabStaff[] = [];
  for (const tab of result.tabs ?? []) {
    if (tab.section == null) looseTabs.push(tab);
    else (tabsBySection[tab.section] ??= []).push(tab);
  }
  const songFlats = result.key ? keyUsesFlats(result.key.root + transposeSemitones, result.key.mode) : false;
  const songMode = transposeMode(result.mode, transposeSemitones, songFlats);
  const transposedSections =
    transposeSemitones === 0
      ? sections
      : sections.map(s => transposeSection(s, transposeSemitones, songFlats));
  const simplifyList = simplifyChanges(transposedSections.flatMap(s => s.chords.map(c => c.symbol)), songFlats);
  const displaySections = simplify && simplifyList.length > 0
    ? transposedSections.map(s => simplifySection(s, s.key ? keyUsesFlats(s.key.root, s.key.mode) : songFlats, currentKey))
    : transposedSections;
  const reasonText: Record<SimplifyReason, string> = {
    dim: t.simplifyDim, halfdim: t.simplifyHalfdim, aug: t.simplifyAug, domExt: t.simplifyDomExt,
    sus: t.simplifySus, color: t.simplifyColor, bass: t.simplifyBass,
  };

  // Smart capo: the chords as they sound, and the capo fret with the easiest shapes for them.
  const sheetCapo = result.capo ?? 0;
  const capoTotal = (((sheetCapo + userCapo) % 12) + 12) % 12;
  const sounding = displaySections.flatMap(s => s.chords.map(c => transposeChordSymbol(c.symbol, capoTotal)));
  const capoSuggestion = sounding.length > 0 ? suggestCapo(sounding, capoTotal) : null;
  const applyCapo = (fret: number) => {
    const delta = fret - capoTotal;
    setUserCapo(c => c + delta);
    setTransposeSemitones(prev => (((prev - delta) % 12) + 12) % 12);
  };

  const selectedChord = selection ? displaySections[selection.s]?.chords[selection.c] ?? null : null;
  const selectedSection = selection ? displaySections[selection.s] : null;
  // The selected chord is read in its section's key (a modulated chorus is in its own key).
  const selectedKey = selectedSection?.key ?? currentKey;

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
    setViewMode('play');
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

  // While chords play, follow along without opening the chord window:
  // on a phone it would cover the player and pop up on every chord.
  function followPlayback(s: number, c: number) {
    setSelection({ s, c });
    setSheetOpen(false);
  }

  const closeSheet = useCallback(() => setSheetOpen(false), []);

  function jumpTo(i: number) {
    document.getElementById(sectionAnchor(i))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Show a place from the teacher notes: select the chord, then scroll once the
  // page has drawn the selection. Scrolling in the same tap as the selection was
  // cut short in Play view on the live site (stopped at 428 px of 3235, 13 Dec
  // 2026); if the smooth scroll is cut short again, finish it at once.
  const pendingJump = useRef<number | null>(null);
  function showPlace(s: number, c: number) {
    if (selection?.s === s && selection.c === c) { jumpTo(s); return; }
    pendingJump.current = s;
    selectChord(s, c);
  }
  useEffect(() => {
    const s = pendingJump.current;
    if (s === null) return;
    pendingJump.current = null;
    const el = () => document.getElementById(sectionAnchor(s));
    let settle: ReturnType<typeof setTimeout> | undefined;
    const frame = requestAnimationFrame(() => {
      el()?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      settle = setTimeout(() => {
        const top = el()?.getBoundingClientRect().top;
        if (top !== undefined && (top < 0 || top > window.innerHeight / 2)) el()?.scrollIntoView({ block: 'start' });
      }, 1000);
    });
    return () => { cancelAnimationFrame(frame); if (settle) clearTimeout(settle); };
  }, [selection]);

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
      const key = selectedKey ?? currentKey;
      const updated = await analyzeSectionChords(selectedSection.name, symbols, key.root_name, key.mode);
      updated.lines = selectedSection.lines || [];
      updated.key_change = selectedSection.key_change;
      handleSectionUpdate(selection.s, updated);
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : 'Could not apply the substitution');
    } finally {
      setApplying(false);
    }
  }

  const handleTranspose = useCallback((semitones: number) => {
    setTransposeSemitones(prev => ((prev + semitones) % 12 + 12) % 12);
  }, []);

  const [freeNarratives, setFreeNarratives] = useState(false);
  useEffect(() => {
    let live = true;
    getLlmStatus().then(s => { if (live) setFreeNarratives(s.free_available); }).catch(() => {});
    return () => { live = false; };
  }, []);
  // A visitor's own key, or the server's free models, can write the narrative.
  const hasApiKey = Boolean(anthropicApiKey || openaiApiKey) || freeNarratives;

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
      if (err instanceof LlmError) setLlmError(err.code === 'llm_busy' ? t.llmBusy : t.llmFailed);
      else setLlmError(err instanceof Error ? err.message : 'LLM analysis failed');
    } finally {
      setLlmLoading(false);
    }
  }

  const counts = countFunctions(displaySections);
  const functions = harmonicFunctions(t);
  const isHebrewTitle = /[\u0590-\u05FF]/.test(result.title || '');

  function colourChips(colored: ChordAnalysis[]) {
    return (
      <span className="flex flex-wrap gap-x-2.5 gap-y-0.5 text-sm font-semibold" dir="ltr">
        {colored.length === 0
          ? <span className="font-normal" style={{ color: 'var(--color-neutral)' }}>{t.diatonic}</span>
          : colored.slice(0, 6).map((c, ci) => {
            const fn = getChordFunction(c);
            const col = FUNCTION_VAR[fn];
            return (
              <span key={ci} className="inline-flex items-center gap-1" style={{ color: col }}>
                {c.symbol}<FunctionMark fn={fn} size={8} color={col} />
              </span>
            );
          })}
        {colored.length > 6 && <span className="font-normal" style={{ color: 'var(--color-neutral)' }}>+{colored.length - 6}</span>}
      </span>
    );
  }

  const inspector = selectedChord && currentKey ? (
    <>
      <ChordDetailPanel
        key={`${selection?.s}-${selection?.c}-${selectedChord.symbol}`}
        chord={selectedChord}
        keyInfo={selectedKey ?? currentKey}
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
        <div className="mx-auto max-w-[76rem] px-4 sm:px-6 pt-4 sm:pt-8 pb-4 sm:pb-8">
          <div className="flex items-end justify-between gap-x-10 gap-y-2 sm:gap-y-5 flex-wrap">
            <div className="min-w-0 w-full sm:w-auto">
              <h1
                id="song-title"
                className="display text-[2.4rem] sm:text-[4rem] lg:text-[4.5rem] break-words"
                dir="auto"
                lang={isHebrewTitle ? 'he' : undefined}
              >
                {result.title || t.untitled}
              </h1>
              {result.artist && (
                <p className="mt-1 sm:mt-2 text-base sm:text-lg" dir="auto" style={{ color: 'var(--color-on-cover-muted)' }}>{result.artist}</p>
              )}
            </div>
            <dl className="shrink-0 m-0">
              <dt className="sr-only">{t.key}</dt>
              <dd className="display text-[1.75rem] sm:text-[2.75rem] m-0 whitespace-nowrap">
                {currentKey ? `${currentKey.root_name} ${modeLabel}` : 'Unknown'}
              </dd>
              {result.key_estimated && (
                <dd className="m-0 text-xs sm:text-sm" dir="auto" style={{ color: 'var(--color-on-cover-muted)' }} data-testid="key-estimated">
                  {t.keyEstimated}
                </dd>
              )}
              {currentKey && songMode && (
                <dd className="m-0 mt-1 text-sm sm:text-base text-end" data-testid="modal-feel">
                  <a href={modeAnchor(songMode.mode)} title={t.modeHeardTitle} style={{ color: 'var(--color-on-cover-muted)' }}>
                    {t.modalFeel.replace('{mode}', modeText(songMode, t))}
                  </a>
                </dd>
              )}
              {currentKey && !songMode && result.modal_color && (
                <dd className="m-0 mt-1 text-sm sm:text-base text-end" data-testid="modal-feel">
                  <a href="#learn-modes" title={t.modalFeelTitle} style={{ color: 'var(--color-on-cover-muted)' }}>
                    {t.modalFeel.replace('{mode}', t[result.modal_color])}
                  </a>
                </dd>
              )}
              {result.no_tab_found && (
                <dd className="m-0 mt-1 text-xs sm:text-sm" dir="auto" style={{ color: 'var(--color-on-cover-muted)' }} data-testid="no-tab-in-sheet">
                  {t.noTabInSheet}
                </dd>
              )}
              {currentKey && (userCapo !== 0 ? capoTotal > 0 : transposeSemitones === 0 && sheetCapo > 0) && (
                <dd className="m-0 mt-1 text-sm sm:text-base text-end" style={{ color: 'var(--color-on-cover-muted)' }} data-testid="sounds-in">
                  {t.soundsIn
                    .replace('{capo}', String(capoTotal))
                    .replace('{key}', `${keyRootName(currentKey.root + capoTotal, currentKey.mode)} ${modeLabel}`)}
                </dd>
              )}
            </dl>
          </div>

          {/* A tab page has no chords: no harmony band or function counts to show. */}
          {!tabOnly && <>
          <div ref={coverBandRef} className="mt-3 sm:mt-7 h-7 sm:h-14 ribbon-in">
            <HarmonyBand sections={displaySections} onJump={jumpTo} label={t.harmonyMap} />
          </div>

          <ul className="mt-2.5 sm:mt-4 flex flex-wrap gap-x-3 sm:gap-x-5 gap-y-1 sm:gap-y-1.5 text-xs sm:text-sm" aria-label={t.harmonyCol}>
            {functions.map(f => (
              <li key={f.id} className="inline-flex items-center gap-2">
                <span aria-hidden className="inline-block h-2.5 w-5" style={{ backgroundColor: `var(--stripe-${f.id === 'secondary_dominant' ? 'secondary-dom' : f.id})` }} />
                <FunctionMark fn={f.id} size={10} />
                <span>{f.name}</span>
                <span className="tabular hidden sm:inline" style={{ color: 'var(--color-on-cover-muted)' }}>{counts[f.id]}</span>
              </li>
            ))}
            {counts.other > 0 && (
              <li className="inline-flex items-center gap-2">
                <span aria-hidden className="inline-block h-2.5 w-5" style={{ backgroundColor: 'var(--stripe-other)' }} />
                <FunctionMark fn="other" size={10} />
                <span>{t.otherNonDiatonic}</span>
                <span className="tabular hidden sm:inline" style={{ color: 'var(--color-on-cover-muted)' }}>{counts.other}</span>
              </li>
            )}
          </ul>
          </>}
        </div>
      </section>

      {/* ── Toolbar ── */}
      <div className="border-b" style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface)' }}>
        <div className="mx-auto max-w-[76rem] px-4 sm:px-6 py-2.5 flex items-center gap-x-4 gap-y-2 flex-wrap">
          {currentKey && (
            <TransposeBar
              currentKey={currentKey} onTranspose={handleTranspose} sheetCapo={sheetCapo}
              capoOverride={userCapo !== 0 ? capoTotal : undefined}
              onReset={() => { setTransposeSemitones(0); setUserCapo(0); setSimplify(false); }}
            />
          )}
          {capoSuggestion && (
            <button
              type="button" className="ui-btn ui-btn-quiet text-sm max-w-full whitespace-normal text-start leading-snug py-1.5" data-testid="smart-capo"
              onClick={() => applyCapo(capoSuggestion.best.fret)}
              title={t.smartCapoHelp}
            >
              {(capoSuggestion.best.fret === 0 ? t.smartCapoNone : t.smartCapo)
                .replace('{fret}', String(capoSuggestion.best.fret))
                .replace('{n}', String(capoSuggestion.best.barres.length))
                .replace('{now}', String(capoSuggestion.now.barres.length))}
            </button>
          )}
          {simplifyList.length > 0 && (
            <button
              type="button" className="ui-btn ui-btn-quiet text-sm" data-testid="simplify-chords"
              aria-pressed={simplify} onClick={() => setSimplify(v => !v)} title={t.simplifyHelp}
            >
              {simplify ? t.simplifyOff : t.simplifyChords}
            </button>
          )}
          <div className="seg order-2 sm:order-none" role="group" aria-label="View">
            <button type="button" aria-pressed={viewMode === 'play'} onClick={() => setViewMode('play')}>{t.playView}</button>
            <button type="button" aria-pressed={viewMode === 'standard'} onClick={() => setViewMode('standard')}>{t.analysisViewLabel}</button>
          </div>
          <div className="order-2 sm:order-none">
            <ShowMenu showFretboard={showFretboard} setShowFretboard={setShowFretboard} />
          </div>
          <div className="flex flex-wrap justify-end items-center gap-1 ms-auto order-1 sm:order-none min-w-0 max-w-full">
            <span className={hasApiKey ? 'contents' : 'hidden sm:contents'}>
            <button
              type="button"
              className="ui-btn ui-btn-quiet"
              onClick={handleLlmAnalysis}
              disabled={llmLoading || !hasApiKey}
              title={!hasApiKey ? t.aiNeedsKey : undefined}
            >
              <Sparkles size={15} aria-hidden /> {llmLoading ? t.generating : t.aiNarrative}
            </button>
            </span>
            {onEditSheet && (
              <button
                type="button"
                className="ui-btn ui-btn-quiet"
                onClick={onEditSheet}
                data-testid="edit-sheet"
                title={t.editSheet}
              >
                <FilePen size={15} aria-hidden /> {t.editSheet}
              </button>
            )}
            {onToggleInput && (
              <button
                type="button"
                className="ui-btn"
                aria-expanded={inputOpen}
                aria-label={t.editInput}
                title={t.editInput}
                onClick={onToggleInput}
              >
                <Pencil size={15} aria-hidden /> <span className="hidden sm:inline">{t.editInput}</span>
              </button>
            )}
          </div>
        </div>
        {simplify && simplifyList.length > 0 && (
          <ul className="mx-auto max-w-[76rem] px-4 sm:px-6 pb-2.5 text-sm space-y-1" data-testid="simplify-notes" aria-label={t.simplifyHeading}>
            {simplifyList.map(c => (
              <li key={c.from}>
                <bdi dir="ltr" className="font-semibold">{c.from} → {c.to}</bdi>{': '}
                {c.reasons.map(r => reasonText[r].replaceAll('{from}', c.from).replaceAll('{to}', c.to)).join(' ')}
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Compact song map, pinned under the header where the side spine doesn't fit */}
      {!coverBandVisible && (
        <div className="cover min-[1400px]:hidden fixed inset-x-0 top-14 z-30" data-pinned-top>
          <div className="mx-auto max-w-[76rem] px-4 sm:px-6 h-6">
            <HarmonyBand sections={displaySections} activeSection={activeSection} onJump={jumpTo} label={t.spineLabel} thin />
          </div>
        </div>
      )}

      <div className="mx-auto max-w-[76rem] px-4 sm:px-6">
        {inputSlot && inputOpen && <div className="pt-6">{inputSlot}</div>}
        {inputSlot && !inputOpen && <div hidden>{inputSlot}</div>}

        {llmError && (
          <p role="alert" className="mt-4 text-sm" style={{ color: 'var(--color-diminished)' }}>
            {t.narrativeFailed} {llmError}
          </p>
        )}
        {llmResult && <div className="mt-6"><LlmNarrative result={llmResult} /></div>}

        {!tabOnly && (
          <TeacherNotes
            sections={displaySections} songKey={currentKey} modalColor={result.modal_color} mode={songMode}
            onShow={showPlace}
          />
        )}

        {showFretboard && (
          <section className="mt-6" aria-label={t.fretboardExplorer}>
            <div className="flex items-center justify-between mb-3 gap-3">
              <h2 className="text-base font-semibold">
                {t.fretboardExplorer}
                {selectedChord && <span style={{ color: 'var(--color-neutral)' }}> {selectedChord.symbol}</span>}
              </h2>
              {selectedChord && (
                <button type="button" onClick={() => setSelection(null)} className="ui-btn ui-btn-quiet">{t.showScaleOnly}</button>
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

        {/* A tab with no chords has nothing for the chord inspector: no side panel. */}
        <div className={tabOnly ? '' : 'lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-12 xl:grid-cols-[minmax(0,1fr)_24rem]'}>
          <div ref={sectionsRef} className="min-w-0">
            {/* Tracklist: every section at a glance */}
            {viewMode === 'standard' && displaySections.length > 1 && (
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
                              {sectionHeadings(displaySections.map(x => x.name), t)[i]}
                            </a>
                            {editedSections.has(i) && <span className="text-sm" style={{ color: 'var(--color-neutral)' }}> ({t.edited})</span>}
                            <div className="sm:hidden mt-1">{colourChips(colored)}</div>
                          </td>
                          <td className="num">{s.chords.length}</td>
                          <td className="hidden sm:table-cell">{colourChips(colored)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </section>
            )}

            {/* Every chord of the song as a guitar diagram (follows transpose and simplify). */}
            <SongChords sections={displaySections} />
            {/* A pasted riff with no chords has no sections: just its tab below. */}
            {displaySections.length === 0 ? null : viewMode === 'play' ? (
              <PlayView sections={displaySections} selected={selection} onSelect={selectChord} textScale={playText.scale} tabsBySection={tabsBySection} onEditStaff={onEditStaff} />
            ) : displaySections.map((section, i) => (
              <div key={i} data-section-index={i}>
                <SectionView
                  anchorId={sectionAnchor(i)}
                  heading={sectionHeadings(displaySections.map(x => x.name), t)[i]}
                  section={section}
                  keyInfo={currentKey}
                  isEdited={editedSections.has(i)}
                  onSectionUpdate={(updated) => handleSectionUpdate(i, updated)}
                  selectedIndex={selection?.s === i ? selection.c : null}
                  onSelectChord={(c) => selectChord(i, c)}
                  onPlaybackChord={(c) => followPlayback(i, c)}
                />
                {tabsBySection[i]?.length ? <TabNotes tabs={tabsBySection[i]} inline onEditStaff={onEditStaff} /> : null}
              </div>
            ))}
            {/* Tab staves read as notes (prototype); the tab as played, not transposed. */}
            {looseTabs.length > 0 && <TabNotes tabs={looseTabs} chordsFromTab={result.chords_from_tab} onEditStaff={onEditStaff} />}
          </div>

          {/* Inspector: one place for the selected chord (desktop) */}
          {isWide && !tabOnly && (
            <aside aria-label={selectedChord ? selectedChord.symbol : t.inspectorEmpty} className="pt-8">
              {/* The colour key sticks on its own, so it stays in view even where
                  the inspector below runs out of room at the end of the song. */}
              <div ref={colourKeyRef} className="sticky top-20 z-10 pb-4" style={{ backgroundColor: 'var(--color-bg)' }}>
                <ColourKey counts={counts} active={selectedChord ? getChordFunction(selectedChord) : null} />
              </div>
              <div
                className="sticky overflow-y-auto pb-8 pe-1"
                style={{ top: `calc(5rem + ${colourKeyHeight}px)`, maxHeight: `calc(100vh - 6rem - ${colourKeyHeight}px)` }}
              >
                {inspector}
              </div>
            </aside>
          )}
        </div>
      </div>

      {/* Song map: the stripe band as a spine down the page edge */}
      <div
        className="hidden min-[1400px]:block fixed z-30 top-24 bottom-10 w-7"
        style={{ insetInlineStart: 'max(0.5rem, calc((100vw - 76rem) / 2 - 3.5rem))' }}
      >
        <div className="h-full py-1.5" style={{ ['--color-on-cover' as string]: 'var(--color-text)' }}>
          <HarmonyBand sections={displaySections} orientation="vertical" activeSection={activeSection} onJump={jumpTo} label={t.spineLabel} thin />
        </div>
      </div>

      {/* Playing tools: auto-scroll and text size, in the play view */}
      {viewMode === 'play' && !(sheetOpen && !isWide) && (
        <ScrollToolbox textIndex={playText.index} onTextIndex={playText.setIndex} />
      )}

      {/* Inspector as a bottom sheet (narrow screens) */}
      {!isWide && sheetOpen && selectedChord && (
        <BottomSheet label={selectedChord.symbol} closeLabel={t.close} onClose={closeSheet}>
          {inspector}
        </BottomSheet>
      )}
    </div>
  );
}

/** One menu for the notation views, so the toolbar stays a single row. */
function ShowMenu({ showFretboard, setShowFretboard }: { showFretboard: boolean; setShowFretboard: (v: boolean) => void }) {
  const { t, notation, setNotation } = useSettings();
  const { open, setOpen, ref } = usePopover();
  const items: { label: string; on: boolean; toggle: () => void }[] = [
    { label: t.viewStaff, on: notation.showStaff, toggle: () => setNotation({ showStaff: !notation.showStaff }) },
    { label: t.viewPiano, on: notation.showPiano, toggle: () => setNotation({ showPiano: !notation.showPiano }) },
    { label: t.viewGuitar, on: notation.showGuitar, toggle: () => setNotation({ showGuitar: !notation.showGuitar }) },
    { label: t.fretboard, on: showFretboard, toggle: () => setShowFretboard(!showFretboard) },
  ];
  const summary = items.filter(i => i.on).map(i => i.label).join(', ') || '–';
  return (
    <div className="relative" ref={ref}>
      <button type="button" className="ui-btn ui-btn-quiet" aria-expanded={open} aria-haspopup="menu" aria-label={`${t.show}: ${summary}`} onClick={() => setOpen(o => !o)}>
        <Eye size={15} aria-hidden className="sm:hidden" style={{ color: 'var(--color-neutral)' }} />
        <span className="hidden sm:inline" style={{ color: 'var(--color-neutral)' }}>{t.show}:</span>
        <span className="max-w-[14rem] truncate">{summary}</span>
        <ChevronDown size={14} aria-hidden />
      </button>
      {open && (
        <div role="menu" className="pop absolute top-full mt-1.5 z-50 w-52 p-1.5" style={{ insetInlineStart: 0 }}>
          {items.map(i => (
            <button
              key={i.label}
              type="button"
              role="menuitemcheckbox"
              aria-checked={i.on}
              onClick={i.toggle}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-[var(--radius-md)] text-sm text-start cursor-pointer hover:bg-[var(--color-surface-2)]"
            >
              <span className="inline-flex items-center justify-center w-4 h-4 rounded-[3px] border" style={{ borderColor: i.on ? 'var(--color-text)' : 'var(--color-border-strong)', backgroundColor: i.on ? 'var(--color-text)' : 'transparent', color: 'var(--color-on-accent)' }}>
                {i.on && <Check size={12} aria-hidden />}
              </span>
              {i.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
