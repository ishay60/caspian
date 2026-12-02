/**
 * ChordSheetView Component
 *
 * Displays bars as visual rectangles with proportional chord segments.
 * Chord width = duration. Sections are collapsible.
 * Supports inline editing: add/remove chords, add/delete bars, drag durations.
 * Supports bar structure editing via BarOverlay: merge/split bars, move chords between bars.
 * Supports bar-aware playback with visual cursor via PlaybackEngine.
 * Keyboard-driven: arrow keys navigate, S splits, M merges, Cmd+D duplicates.
 */

import { useState, useRef, useEffect, useCallback } from 'react';
import { Plus, Pencil, LayoutGrid, ChevronRight, ChevronDown, Play, Square } from 'lucide-react';
import type { Section, BarAnalysis, ChordAnalysis, Bar } from '../types';
import { BarDisplay } from './BarDisplay';
import { BarOverlay } from './BarOverlay';
import { PlaybackEngine, type PlaybackCursor } from '../lib/playbackEngine';
import { useBarKeyboardNavigation } from '../hooks/useBarKeyboardNavigation';
import './ChordSheetView.css';

interface ChordSheetViewProps {
  section: Section;
  onChordSelect?: (chord: ChordAnalysis) => void;
  selectedChord?: ChordAnalysis | null;
  onSectionUpdate?: (updated: Section) => void;
}

export function ChordSheetView({
  section,
  onChordSelect,
  selectedChord,
  onSectionUpdate,
}: ChordSheetViewProps) {
  const [editable, setEditable] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [barDurations, setBarDurations] = useState<Record<number, number[]>>({});
  const [showBarOverlay, setShowBarOverlay] = useState(false);
  const hasBarData = section.bars && section.bars.length > 0;
  const timeSignature: [number, number] = [4, 4];

  // Selection state
  const [selectedBarIndex, setSelectedBarIndex] = useState<number | null>(null);
  const [selectedChordInBar, setSelectedChordInBar] = useState<number | null>(null);

  // Playback state
  const [playing, setPlaying] = useState(false);
  const [cursor, setCursor] = useState<PlaybackCursor | null>(null);
  const [bpm, setBpm] = useState(90);
  const engineRef = useRef<PlaybackEngine | null>(null);

  // Cleanup on unmount
  useEffect(() => {
    return () => { engineRef.current?.destroy(); };
  }, []);

  // Stop when section data changes
  useEffect(() => {
    if (playing) stopPlayback();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [section]);

  // Clear selection when clicking outside this section, so only one
  // section ever owns the keyboard shortcuts.
  const rootRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (selectedBarIndex === null) return;
    function onPointerDown(e: PointerEvent) {
      if (!rootRef.current?.contains(e.target as Node)) {
        setSelectedBarIndex(null);
        setSelectedChordInBar(null);
      }
    }
    document.addEventListener('pointerdown', onPointerDown);
    return () => document.removeEventListener('pointerdown', onPointerDown);
  }, [selectedBarIndex]);

  // Clear selection when exiting edit mode
  useEffect(() => {
    if (!editable) {
      setSelectedBarIndex(null);
      setSelectedChordInBar(null);
    }
  }, [editable]);

  const stopPlayback = useCallback(() => {
    engineRef.current?.stop();
    engineRef.current = null;
    setPlaying(false);
    setCursor(null);
  }, []);

  const startPlayback = useCallback(() => {
    if (!section.bars || section.bars.length === 0) return;

    const engine = new PlaybackEngine(
      {
        onCursorChange: (c) => {
          setCursor(c);
          if (c && section.bars) {
            const chord = section.bars[c.barIndex]?.chord_analyses[c.chordIndexInBar];
            if (chord && onChordSelect) onChordSelect(chord);
          }
        },
      },
      { bpm, volume: 0.5, metronome: true, countIn: false },
    );

    engine.loadBars(section.bars, timeSignature[0]);
    engineRef.current = engine;
    setPlaying(true);
    engine.play();
  }, [section.bars, bpm, timeSignature, onChordSelect]);

  const togglePlayback = useCallback(() => {
    if (playing) stopPlayback(); else startPlayback();
  }, [playing, stopPlayback, startPlayback]);

  // Sync BPM to engine
  useEffect(() => {
    engineRef.current?.updateConfig({ bpm });
  }, [bpm]);

  function handleDurationsChange(barIndex: number, durations: number[]) {
    setBarDurations((prev) => ({ ...prev, [barIndex]: durations }));
  }

  function resetDurations(barIndex?: number) {
    if (barIndex !== undefined) {
      setBarDurations((prev) => {
        const next = { ...prev };
        delete next[barIndex];
        return next;
      });
    } else {
      setBarDurations({});
    }
  }

  /** Add a chord to the end of a bar's chord list */
  function handleAddChord(barIndex: number, symbol: string) {
    if (!section.bars || !onSectionUpdate) return;
    const bars = section.bars.map((b, i) => {
      if (i !== barIndex) return b;
      const newChord = createMinimalChord(symbol);
      const newChords = [...b.chord_analyses, newChord];
      return {
        ...b,
        chord_analyses: newChords,
        harmonic_rhythm: harmonicRhythm(newChords.length),
      };
    });
    resetDurations(barIndex);
    onSectionUpdate({ ...section, bars });
  }

  /** Remove a chord from a bar; if bar becomes empty, remove the bar */
  function handleRemoveChord(barIndex: number, chordIndex: number) {
    if (!section.bars || !onSectionUpdate) return;
    let bars = section.bars.map((b, i) => {
      if (i !== barIndex) return b;
      const newChords = b.chord_analyses.filter((_, ci) => ci !== chordIndex);
      return {
        ...b,
        chord_analyses: newChords,
        harmonic_rhythm: harmonicRhythm(newChords.length),
      };
    });
    bars = bars
      .filter((b) => b.chord_analyses.length > 0)
      .map((b, i) => ({ ...b, bar_index: i }));
    resetDurations();
    onSectionUpdate({ ...section, bars });
  }

  /** Delete an entire bar */
  function handleDeleteBar(barIndex: number) {
    if (!section.bars || !onSectionUpdate) return;
    const bars = section.bars
      .filter((_, i) => i !== barIndex)
      .map((b, i) => ({ ...b, bar_index: i }));
    resetDurations();
    onSectionUpdate({ ...section, bars });
  }

  /** Add a new empty bar at the end */
  function handleAddBar() {
    if (!onSectionUpdate) return;
    const bars = [...(section.bars || [])];
    bars.push({
      bar_index: bars.length,
      chord_analyses: [],
      harmonic_rhythm: 'static',
      has_riff: false,
    });
    onSectionUpdate({ ...section, bars });
  }

  /** Split a bar at a chord index: chords [0..splitAt-1] stay, [splitAt..end] go to new bar */
  function handleSplitBar(barIndex: number, splitAtChordIndex: number) {
    if (!section.bars || !onSectionUpdate) return;
    const bar = section.bars[barIndex];
    if (!bar) return;
    const leftChords = bar.chord_analyses.slice(0, splitAtChordIndex);
    const rightChords = bar.chord_analyses.slice(splitAtChordIndex);
    if (leftChords.length === 0 || rightChords.length === 0) return;

    const newBars = [...section.bars];
    newBars.splice(barIndex, 1,
      { ...bar, chord_analyses: leftChords, harmonic_rhythm: harmonicRhythm(leftChords.length) },
      { ...bar, chord_analyses: rightChords, harmonic_rhythm: harmonicRhythm(rightChords.length) },
    );
    const reindexed = newBars.map((b, i) => ({ ...b, bar_index: i }));
    resetDurations();
    onSectionUpdate({ ...section, bars: reindexed });
  }

  /** Merge bar at barIndex with bar at barIndex+1 */
  function handleMergeBars(barIndex: number) {
    if (!section.bars || !onSectionUpdate) return;
    if (barIndex >= section.bars.length - 1) return;
    const left = section.bars[barIndex];
    const right = section.bars[barIndex + 1];
    const mergedChords = [...left.chord_analyses, ...right.chord_analyses];

    const newBars = [...section.bars];
    newBars.splice(barIndex, 2, {
      ...left,
      chord_analyses: mergedChords,
      harmonic_rhythm: harmonicRhythm(mergedChords.length),
      has_riff: left.has_riff || right.has_riff,
    });
    const reindexed = newBars.map((b, i) => ({ ...b, bar_index: i }));
    resetDurations();
    onSectionUpdate({ ...section, bars: reindexed });
  }

  /** Duplicate a bar, inserting the copy after the original */
  function handleDuplicateBar(barIndex: number) {
    if (!section.bars || !onSectionUpdate) return;
    const bar = section.bars[barIndex];
    if (!bar) return;
    const clone = {
      ...bar,
      chord_analyses: bar.chord_analyses.map((c) => ({ ...c })),
    };

    const newBars = [...section.bars];
    newBars.splice(barIndex + 1, 0, clone);
    const reindexed = newBars.map((b, i) => ({ ...b, bar_index: i }));
    resetDurations();
    onSectionUpdate({ ...section, bars: reindexed });
  }

  /** Auto-create bars from flat chord list (one chord per bar) */
  function handleAutoCreateBars() {
    if (!section.chords.length || !onSectionUpdate) return;
    const bars: BarAnalysis[] = section.chords.map((chord, i) => ({
      bar_index: i,
      chord_analyses: [chord],
      harmonic_rhythm: 'static',
      has_riff: false,
    }));
    resetDurations();
    onSectionUpdate({ ...section, bars });
  }

  /** Extract flat chord sequence from current bars */
  function extractChordSequence(): string[] {
    if (!section.bars) return [];
    return section.bars.flatMap((bar) =>
      bar.chord_analyses.map((c) => c.symbol)
    );
  }

  /** Calculate initial bar line positions from current bar structure */
  function calculateInitialBarLines(): { position: number }[] {
    if (!section.bars) return [];
    const barLines: { position: number }[] = [];
    let cumulativeCount = 0;
    for (let i = 0; i < section.bars.length - 1; i++) {
      cumulativeCount += section.bars[i].chord_analyses.length;
      barLines.push({ position: cumulativeCount });
    }
    return barLines;
  }

  /** Convert BarOverlay's Bar[] output back to BarAnalysis[], preserving existing analysis data */
  function handleBarsComplete(newBars: Bar[]) {
    if (!onSectionUpdate) return;

    const existingChords: ChordAnalysis[] = section.bars
      ? section.bars.flatMap((bar) => bar.chord_analyses)
      : [];

    let chordCursor = 0;

    const newBarAnalyses: BarAnalysis[] = newBars.map((bar, barIdx) => {
      const chordAnalyses: ChordAnalysis[] = bar.content.chords.map((barChord) => {
        if (
          chordCursor < existingChords.length &&
          existingChords[chordCursor].symbol === barChord.symbol
        ) {
          return existingChords[chordCursor++];
        }

        for (let i = chordCursor; i < existingChords.length; i++) {
          if (existingChords[i].symbol === barChord.symbol) {
            const matched = existingChords[i];
            existingChords.splice(i, 1);
            return matched;
          }
        }

        return createMinimalChord(barChord.symbol);
      });

      return {
        bar_index: barIdx,
        chord_analyses: chordAnalyses,
        harmonic_rhythm: harmonicRhythm(chordAnalyses.length),
        has_riff: false,
      };
    });

    resetDurations();
    onSectionUpdate({ ...section, bars: newBarAnalyses });
    setShowBarOverlay(false);
  }

  // Keyboard navigation
  useBarKeyboardNavigation({
    bars: section.bars || [],
    selectedBarIndex,
    selectedChordInBar,
    onSelectBar: setSelectedBarIndex,
    onSelectChord: setSelectedChordInBar,
    onSplitBar: handleSplitBar,
    onMergeBars: handleMergeBars,
    onDuplicateBar: handleDuplicateBar,
    onDeleteBar: handleDeleteBar,
    onRemoveChord: handleRemoveChord,
    editable,
  });

  // --- NO BAR DATA ---
  if (!hasBarData) {
    return (
      <div className="chord-sheet-view chord-sheet-view--empty">
        <div className="section-header">
          <h3 className="section-name">{section.name}</h3>
        </div>
        {section.chords.length > 0 ? (
          <div className="empty-state">
            <LayoutGrid size={32} strokeWidth={1.5} />
            <p>No bar structure for this section</p>
            <button className="btn-primary" onClick={handleAutoCreateBars}>
              <Plus size={16} />
              Create Bars ({section.chords.length} chords)
            </button>
          </div>
        ) : (
          <div className="empty-state">
            <p>No chords in this section</p>
          </div>
        )}
      </div>
    );
  }

  // --- MAIN VIEW ---
  const barCount = section.bars!.length;
  const chordSummary = section.bars!
    .map((b) => b.chord_analyses.map((c) => c.symbol).join(' '))
    .join(' | ');

  return (
    <div className="chord-sheet-view" ref={rootRef}>
      {/* Section header */}
      <div className="section-header">
        <div className="section-header-left">
          <button
            className="btn-icon btn-collapse"
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand section' : 'Collapse section'}
          >
            {collapsed ? <ChevronRight size={16} /> : <ChevronDown size={16} />}
          </button>
          <h3 className="section-name">{section.name}</h3>
          <div className="time-signature">
            <span className="numerator">{timeSignature[0]}</span>
            <span className="separator">/</span>
            <span className="denominator">{timeSignature[1]}</span>
          </div>
          <span className="bar-count">{barCount} bars</span>
        </div>
        <div className="section-header-actions">
          {/* Play/Stop button */}
          {!collapsed && (
            <button
              className={`btn-icon ${playing ? 'btn-icon--active' : ''}`}
              onClick={togglePlayback}
              title={playing ? 'Stop playback' : 'Play section'}
            >
              {playing ? <Square size={16} /> : <Play size={16} />}
            </button>
          )}

          {/* BPM (visible during playback) */}
          {playing && (
            <div className="playback-bpm">
              <input
                type="range" min={40} max={200} step={1} value={bpm}
                onChange={(e) => setBpm(Number(e.target.value))}
                className="bpm-slider"
              />
              <span className="bpm-label">{bpm}</span>
            </div>
          )}

          {/* Cursor indicator */}
          {cursor && (
            <span className="playback-cursor-label">
              Bar {cursor.barIndex + 1} · Beat {cursor.beat}
            </span>
          )}

          {onSectionUpdate && !collapsed && !playing && (
            <>
              <button
                className={`btn-icon ${showBarOverlay ? 'btn-icon--active' : ''}`}
                onClick={() => {
                  setShowBarOverlay(!showBarOverlay);
                  if (!showBarOverlay) setEditable(false);
                }}
                title="Restructure bar boundaries"
              >
                <LayoutGrid size={16} />
              </button>
              <button
                className={`btn-icon ${editable ? 'btn-icon--active' : ''}`}
                onClick={() => {
                  setEditable(!editable);
                  if (!editable) setShowBarOverlay(false);
                }}
                title={editable ? 'Done editing' : 'Edit bars'}
              >
                <Pencil size={16} />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Keyboard hints (edit mode) */}
      {editable && !showBarOverlay && (
        <div className="keyboard-hints">
          <span className="hint"><kbd>←</kbd><kbd>→</kbd> Navigate</span>
          <span className="hint"><kbd>S</kbd> Split</span>
          <span className="hint"><kbd>M</kbd> Merge</span>
          <span className="hint"><kbd>⌘D</kbd> Duplicate</span>
          <span className="hint"><kbd>⌫</kbd> Delete</span>
          <span className="hint"><kbd>Esc</kbd> Done</span>
        </div>
      )}

      {/* Collapsed: show chord summary */}
      {collapsed ? (
        <div className="collapsed-summary">{chordSummary}</div>
      ) : showBarOverlay ? (
        /* Bar structure editing mode via BarOverlay */
        <BarOverlay
          chordSequence={extractChordSequence()}
          initialBarLines={calculateInitialBarLines()}
          initialTimeSignature={timeSignature}
          onBarsComplete={handleBarsComplete}
          onCancel={() => setShowBarOverlay(false)}
        />
      ) : (
        /* Expanded: show bar grid */
        <div className="bars-container">
          {section.bars!.map((bar, index) => (
            <BarDisplay
              key={`bar-${index}-${bar.chord_analyses.length}`}
              bar={bar}
              barIndex={index}
              timeSignature={timeSignature}
              editable={editable}
              durations={barDurations[index]}
              onDurationsChange={handleDurationsChange}
              onChordSelect={onChordSelect}
              selectedChord={selectedChord}
              onAddChord={handleAddChord}
              onRemoveChord={handleRemoveChord}
              onDeleteBar={handleDeleteBar}
              onSplitBar={handleSplitBar}
              onMergeBars={handleMergeBars}
              isSelected={selectedBarIndex === index}
              selectedChordIndex={selectedBarIndex === index ? selectedChordInBar : null}
              onSelect={(bi) => {
                setSelectedBarIndex(bi);
                setSelectedChordInBar(null);
              }}
              onSelectChord={(ci) => {
                setSelectedBarIndex(index);
                setSelectedChordInBar(ci);
              }}
              isPlaying={cursor?.barIndex === index}
              playingBeat={cursor?.barIndex === index ? cursor.beat : undefined}
            />
          ))}

          {/* Add bar button (edit mode only) */}
          {editable && (
            <button
              className="add-bar-button"
              onClick={handleAddBar}
              title="Add new bar"
            >
              <Plus size={24} />
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** Create a minimal ChordAnalysis for a newly entered chord symbol */
function createMinimalChord(symbol: string): ChordAnalysis {
  const rootMatch = symbol.match(/^[A-G][#b]?/);
  const rootName = rootMatch ? rootMatch[0] : symbol;
  return {
    symbol,
    root_name: rootName,
    root: 0,
    quality: '',
    bass_name: rootName,
    bass: 0,
    pitches: [],
    is_inverted: false,
    roman_numeral: '?',
    is_diatonic: false,
    diatonic_in_scales: [],
    interpretations: [],
    bass_motion_from_previous: null,
    common_tones_with_previous: [],
    common_tones_with_next: [],
    deceptive_resolution: null,
    secondary_dominant: null,
  };
}

function harmonicRhythm(count: number): string {
  if (count <= 1) return 'static';
  if (count === 2) return 'half-bar';
  return 'per-beat';
}
