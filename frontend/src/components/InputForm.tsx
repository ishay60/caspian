import { useState, useEffect, useRef } from 'react';
import { detectFormat } from '../api';
import type { DetectFormatResponse } from '../types';
import { useSettings } from '../lib/settingsContext';
import { FormatBadge } from './FormatBadge';
import { FormatSelector } from './FormatSelector';
import { ParsePreview } from './ParsePreview';
import { chordSheetFromHtml } from '../lib/chordHtmlPaste';

interface Props {
  onAnalyze: (text: string) => void;
  loading: boolean;
  /** The pasted text; owned by the app so it survives tabs and Edit input. */
  text: string;
  onTextChange: (text: string) => void;
  /** Extra controls above the textarea (e.g. "Scan a photo"). */
  extraActions?: React.ReactNode;
}

const PLACEHOLDER = `key: Am
title: שם השיר
artist: שם האמן

[verse]
D Am | מילות השיר
Am C | עוד שורה

[chorus]
D#dim Am/E | מילות הפזמון`;

export function InputForm({ onAnalyze, loading, text, onTextChange: setText, extraActions }: Props) {
  const { t } = useSettings();
  const [detectedFormat, setDetectedFormat] = useState<DetectFormatResponse | null>(null);
  const [selectedFormat, setSelectedFormat] = useState<string>('auto');
  const [showFormatSelector, setShowFormatSelector] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [isDetecting, setIsDetecting] = useState(false);
  const [emptyHint, setEmptyHint] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const debounceTimerRef = useRef<number | null>(null);


  // Debounced format detection
  useEffect(() => {
    if (debounceTimerRef.current !== null) {
      window.clearTimeout(debounceTimerRef.current);
    }
    if (!text.trim()) {
      setDetectedFormat(null);
      return;
    }
    debounceTimerRef.current = window.setTimeout(() => {
      setIsDetecting(true);
      const formatHint = selectedFormat === 'auto' ? undefined : selectedFormat;
      detectFormat(text, formatHint)
        .then((result) => {
          setDetectedFormat(result);
          setIsDetecting(false);
        })
        .catch((err) => {
          console.error('Format detection failed:', err);
          setIsDetecting(false);
        });
    }, 500);
    return () => {
      if (debounceTimerRef.current !== null) {
        window.clearTimeout(debounceTimerRef.current);
      }
    };
  }, [text, selectedFormat]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (text.trim()) {
      setEmptyHint(false);
      onAnalyze(text);
    } else {
      setEmptyHint(true);
      textareaRef.current?.focus();
    }
  }

  // A sheet copied from a site that boxes each chord (Nagnu, Negina, Chordie,
  // Songsterr): its plain text has a line per box, so read the copied HTML,
  // which still has the lines and words.
  function handlePaste(e: React.ClipboardEvent<HTMLTextAreaElement>) {
    const sheet = chordSheetFromHtml(e.clipboardData.getData('text/html'));
    if (!sheet) return;
    e.preventDefault();
    const el = e.currentTarget;
    const start = el.selectionStart ?? text.length;
    const end = el.selectionEnd ?? text.length;
    setText(text.slice(0, start) + sheet + text.slice(end));
    if (emptyHint) setEmptyHint(false);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && text.trim() && !loading) {
      e.preventDefault();
      onAnalyze(text);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div className="flex items-end justify-between gap-3 flex-wrap">
        <div>
          <label htmlFor="chord-input" className="block text-base font-semibold">
            {t.inputLabel}
          </label>
          <p id="chord-input-help" className="text-sm mt-0.5 max-w-[52ch]" style={{ color: 'var(--color-neutral)' }}>
            {t.inputHelp}
          </p>
        </div>
        <div className="flex items-center gap-1">
          {extraActions}
        </div>
      </div>

      <textarea
        id="chord-input"
        aria-describedby="chord-input-help"
        value={text}
        ref={textareaRef}
        onChange={(e) => { setText(e.target.value); if (emptyHint) setEmptyHint(false); }}
        aria-invalid={emptyHint || undefined}
        onKeyDown={handleKeyDown}
        onPaste={handlePaste}
        placeholder={PLACEHOLDER}
        className="field lead-sheet h-36 sm:h-64 resize-y"
        style={{ lineHeight: 1.6, padding: '0.9rem 1rem' }}
        dir="ltr"
        spellCheck={false}
      />

      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-2 relative min-h-9">
          {detectedFormat && !isDetecting && (
            <FormatBadge
              format={detectedFormat.format}
              confidence={detectedFormat.confidence}
              isManual={selectedFormat !== 'auto'}
              onClick={() => setShowFormatSelector(!showFormatSelector)}
            />
          )}
          {isDetecting && (
            <span className="text-sm" style={{ color: 'var(--color-neutral)' }} aria-live="polite">
              Reading format…
            </span>
          )}
          {showFormatSelector && (
            <FormatSelector
              selectedFormat={selectedFormat}
              onSelect={setSelectedFormat}
              onClose={() => setShowFormatSelector(false)}
            />
          )}
        </div>
        <button type="submit" disabled={loading} className="ui-btn ui-btn-primary ui-btn-lg">
          {loading && (
            <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" aria-hidden>
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
          )}
          {loading ? t.analyzing : t.analyze}
        </button>
      </div>

      {emptyHint && (
        <p role="alert" className="text-sm" style={{ color: 'var(--color-diminished)' }}>
          Paste a chord sheet above first.
        </p>
      )}

      {detectedFormat && (
        <ParsePreview
          preview={detectedFormat.preview || null}
          isLoading={isDetecting}
          error={detectedFormat.error}
          isExpanded={showPreview}
          onToggle={() => setShowPreview(!showPreview)}
        />
      )}
    </form>
  );
}
