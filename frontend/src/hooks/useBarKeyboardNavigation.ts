/**
 * Keyboard navigation hook for bar editing.
 *
 * Arrow keys navigate between bars/chords. Single-key shortcuts
 * (S, M) only fire when no text input is focused.
 */

import { useEffect } from 'react';
import type { BarAnalysis } from '../types';

interface UseBarKeyboardNavigationProps {
  bars: BarAnalysis[];
  selectedBarIndex: number | null;
  selectedChordInBar: number | null;
  onSelectBar: (index: number | null) => void;
  onSelectChord: (index: number | null) => void;
  onSplitBar: (barIndex: number, splitAt: number) => void;
  onMergeBars: (barIndex: number) => void;
  onDuplicateBar: (barIndex: number) => void;
  onDeleteBar: (barIndex: number) => void;
  onRemoveChord: (barIndex: number, chordIndex: number) => void;
  editable: boolean;
}

export function useBarKeyboardNavigation({
  bars,
  selectedBarIndex,
  selectedChordInBar,
  onSelectBar,
  onSelectChord,
  onSplitBar,
  onMergeBars,
  onDuplicateBar,
  onDeleteBar,
  onRemoveChord,
  editable,
}: UseBarKeyboardNavigationProps) {
  useEffect(() => {
    if (!editable || selectedBarIndex === null) return;

    function isTyping() {
      const el = document.activeElement;
      if (!el) return false;
      const tag = el.tagName;
      return tag === 'INPUT' || tag === 'TEXTAREA' || (el as HTMLElement).isContentEditable;
    }

    function handleKeyDown(e: KeyboardEvent) {
      if (selectedBarIndex === null) return;
      const bar = bars[selectedBarIndex];
      if (!bar) return;

      const chordCount = bar.chord_analyses.length;

      switch (e.key) {
        // --- Navigation ---
        case 'ArrowRight': {
          e.preventDefault();
          if (selectedChordInBar !== null && selectedChordInBar < chordCount - 1) {
            onSelectChord(selectedChordInBar + 1);
          } else if (selectedBarIndex < bars.length - 1) {
            onSelectBar(selectedBarIndex + 1);
            onSelectChord(0);
          }
          break;
        }
        case 'ArrowLeft': {
          e.preventDefault();
          if (selectedChordInBar !== null && selectedChordInBar > 0) {
            onSelectChord(selectedChordInBar - 1);
          } else if (selectedBarIndex > 0) {
            const prevBar = bars[selectedBarIndex - 1];
            onSelectBar(selectedBarIndex - 1);
            onSelectChord(prevBar.chord_analyses.length - 1);
          }
          break;
        }
        case 'ArrowDown': {
          e.preventDefault();
          const next = Math.min(selectedBarIndex + 4, bars.length - 1);
          onSelectBar(next);
          onSelectChord(0);
          break;
        }
        case 'ArrowUp': {
          e.preventDefault();
          const prev = Math.max(selectedBarIndex - 4, 0);
          onSelectBar(prev);
          onSelectChord(0);
          break;
        }

        // --- Cmd+D: Duplicate ---
        case 'd': {
          if (e.metaKey || e.ctrlKey) {
            e.preventDefault();
            onDuplicateBar(selectedBarIndex);
            onSelectBar(selectedBarIndex + 1);
          }
          break;
        }

        // --- Delete / Backspace ---
        case 'Delete':
        case 'Backspace': {
          if (isTyping()) break;
          e.preventDefault();
          if (selectedChordInBar !== null && chordCount > 0) {
            onRemoveChord(selectedBarIndex, selectedChordInBar);
            if (selectedChordInBar > 0) onSelectChord(selectedChordInBar - 1);
            else onSelectChord(0);
          } else {
            onDeleteBar(selectedBarIndex);
            if (selectedBarIndex > 0) onSelectBar(selectedBarIndex - 1);
            else if (bars.length > 1) onSelectBar(0);
            else onSelectBar(null);
          }
          break;
        }

        // --- S: Split at selected chord ---
        case 's': {
          if (isTyping() || e.metaKey || e.ctrlKey) break;
          if (selectedChordInBar !== null && selectedChordInBar > 0) {
            e.preventDefault();
            onSplitBar(selectedBarIndex, selectedChordInBar);
          }
          break;
        }

        // --- M: Merge with next bar ---
        case 'm': {
          if (isTyping() || e.metaKey || e.ctrlKey) break;
          if (selectedBarIndex < bars.length - 1) {
            e.preventDefault();
            onMergeBars(selectedBarIndex);
          }
          break;
        }

        // --- Escape: Deselect ---
        case 'Escape': {
          onSelectBar(null);
          onSelectChord(null);
          break;
        }
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [
    editable,
    bars,
    selectedBarIndex,
    selectedChordInBar,
    onSelectBar,
    onSelectChord,
    onSplitBar,
    onMergeBars,
    onDuplicateBar,
    onDeleteBar,
    onRemoveChord,
  ]);
}
