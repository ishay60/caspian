import { useState, useRef, useEffect, lazy, Suspense } from 'react';
import type { AnalysisResult } from './types';
import { analyzeChords, fetchSheet } from './api';
import { SettingsProvider, useSettings } from './lib/settingsContext';
import { AuthProvider } from './lib/authContext';
import { InputForm } from './components/InputForm';
import { AnalysisView } from './components/AnalysisView';
import { SectionSplitter } from './components/SectionSplitter';
import { SettingsBar } from './components/SettingsBar';
import { SongLibrary } from './components/SongLibrary';
import { UserMenu } from './components/UserMenu';
import { harmonicFunctions } from './lib/chordColor';
import { FunctionMark } from './components/FunctionMark';
import { SongSearch } from './components/SongSearch';
import { LyricsChordEditor } from './components/LyricsChordEditor';
import { SheetUpload } from './components/SheetUpload';

const Tuner = lazy(() => import('./components/Tuner').then(m => ({ default: m.Tuner })));

const SAMPLE_INPUT = `key: Am
title: יום שישי חזר
artist: מתי כספי

[intro]
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D
D Am

[verse]
D Am | יום שישי חזר
Am C | בלי שום חדשות
C Em B | יום שישי אכזר
D Am E | שוב שעות קשות
D Am | שמונה השעה
Am C | תכניות לי אין
Am F Em B | ואני מונה שתי אפשרויות

[bridge]
D Am Bsus7
A E7 A E7
Gsus4 C G F
Am C F C | מיד אבטל אותה אך
Am/C Bm7b5 | המודד את הרחובות
Dm A/C# | נחמד דבר שיקרה עד
Am/E D#dim | יש אולי סיכוי קרוב
F#dim F | ברחוב עדן גן למצוא
D Am E Dm | טוב לילה גם ואולי
D Am | תכנית כבר לי יש

[verse]
Am C | במדרגות אור
C Em B | מכונית לי יש
D Am E | חגיגות לי אין
D Am | מאוד ירוק גל
Am C | העיריה עד
Am E | לאותת מה אין
F Em B | לאהוב מי אין

[bridge]
D Am Bsus7
A E7 A E7
Gsus4 C G F
Am C F C | לאט מתקרב חלומי
Am/C Bm7b5 | הארורה השעה
Dm A/C# | כמעט שלוש כבר היא עכשיו
Am/E D#dim | יש אולי סיכוי קרוב
F#dim F | ברחוב עדן גן למצוא
D Am E Dm | טוב לילה גם ואולי
D Am | אחד סיבוב עוד

[verse]
Am C | ומר רע לי, רע
C Em B | נפחד אני שוב
D Am E | נגמר והטנק
D Am | מת כבר הסיכוי
Am C | צהוב הרמזור
F Em B | לאותת מה אין
Am E | לאהוב מי אין

[bridge]
D Am Bsus7
A E7 A E7
Gsus4 C G F
Am C F C | וים שבת יום מעט עוד
Am/C Bm7b5 | מידי גדולה והמיטה
Dm A/C# | ומיילל דפוק אני אם
Am/E D#dim | קיים אני משמע
F#dim F | ברחוב עדן גן למצוא
D Am E Dm | טוב לילה שום לא וגם
D Am | אחד סיבוב עוד

[verse]
Am C | ומר לי רע
C Em B | נפחד אני שוב
D Am E | נגמר והטנק
D Am | מת כבר הסיכוי
Am C | צהוב הרמזור
F Em B | לאותת מה אין
Am E | לאהוב מי אין

[outro]
D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E
Am Am D D Am Am D D
C C Am B Em Em Em E`;

function AppContent() {
  const { t } = useSettings();
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSplitter, setShowSplitter] = useState(false);
  const [showTuner, setShowTuner] = useState(false);
  const [inputMode, setInputMode] = useState<'paste' | 'lyrics' | 'search'>('paste');
  const [showSheetUpload, setShowSheetUpload] = useState(false);
  const [scannedText, setScannedText] = useState<string | undefined>(undefined);
  const [inputOpen, setInputOpen] = useState(false);
  const currentInputRef = useRef<string>('');
  const currentSourceRef = useRef<string>(''); // set when the song came from search

  useEffect(() => {
    if (!showTuner) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setShowTuner(false); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [showTuner]);

  async function handleAnalyze(text: string) {
    currentInputRef.current = text;
    currentSourceRef.current = '';
    setLoading(true);
    setError(null);
    setShowSplitter(false);
    try {
      const data = await analyzeChords(text);
      setResult(data);
      setInputOpen(false);
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (data.segmentation_suggested && data.pairs && data.pairs.length > 0) {
        setShowSplitter(true);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  async function handleSegmentedSubmit(formatAText: string) {
    currentInputRef.current = formatAText;
    currentSourceRef.current = '';
    setLoading(true);
    setError(null);
    setShowSplitter(false);
    try {
      const data = await analyzeChords(formatAText);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  function handleSkipSegmentation() {
    setShowSplitter(false);
  }

  async function handleLoadFromLibrary(song: { inputText: string; sourceUrl?: string }) {
    if (!song.sourceUrl) return handleAnalyze(song.inputText);
    setLoading(true);
    setError(null);
    try {
      handleSongSelected(await fetchSheet(song.sourceUrl), song.sourceUrl);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  function handleSongSelected(analysis: AnalysisResult, sourceUrl: string) {
    // A searched song is its source, not the last pasted text.
    currentInputRef.current = '';
    currentSourceRef.current = sourceUrl;
    setResult(analysis);
    setInputOpen(false);
    setShowSplitter(false);
    setError(null);
  }

  function handleScanComplete(inputText: string) {
    setScannedText(inputText);
    setInputMode('paste');
    setShowSheetUpload(false);
  }

  async function handleLyricsComplete(sections: { name: string; lines: { chords: [number, string][]; lyrics: string }[] }[]) {
    // Convert lyrics editor format to text format for analysis
    // For now, use a simple text representation
    // TODO: Use /api/convert-lyrics endpoint for better integration
    const textLines: string[] = [];

    sections.forEach(section => {
      textLines.push(`[${section.name}]`);
      section.lines.forEach(line => {
        if (line.chords.length > 0) {
          // Build chord line
          let chordLine = '';
          let lastPos = 0;
          line.chords.forEach(([pos, chord]) => {
            chordLine += ' '.repeat(Math.max(0, pos - lastPos)) + chord;
            lastPos = pos + chord.length;
          });
          textLines.push(chordLine);
        }
        if (line.lyrics) {
          textLines.push(line.lyrics);
        }
      });
      textLines.push(''); // Empty line between sections
    });

    const text = textLines.join('\n');
    await handleAnalyze(text);
  }

  const functions = harmonicFunctions(t);
  const hasResult = Boolean(result);
  const legend = functions.map(f => (
    <div key={f.id} className="grid grid-cols-[2.25rem_1fr] gap-x-3 items-baseline">
      <span aria-hidden className="block h-[0.9rem] w-9 translate-y-[2px]" style={{ backgroundColor: f.color }} />
      <div className="text-[0.9375rem] leading-snug">
        <dt className="inline-flex items-center gap-1.5 font-semibold"><FunctionMark fn={f.id} size={10} />{f.name}.</dt>
        <dd className="inline" style={{ color: 'var(--color-on-cover-muted)' }}> {f.def}</dd>
      </div>
    </div>
  ));
  const tabs = [
    { id: 'paste' as const, label: t.pasteText },
    { id: 'lyrics' as const, label: t.lyricsFirst },
    { id: 'search' as const, label: t.searchOnline },
  ];

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--color-bg)', color: 'var(--color-text)' }}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:z-[60] ui-btn"
        style={{ insetInlineStart: '0.5rem' }}
      >
        {t.skipToContent}
      </a>

      <header className="cover sticky top-0 z-40">
        <div className="mx-auto max-w-[76rem] px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
          <a href="/" className="no-underline" style={{ color: 'var(--color-on-cover)' }}>
            <span className="display text-[2.1rem] inline-block translate-y-[3px]">{t.appName}</span>
          </a>
          <nav aria-label={t.mainNav} className="flex items-center gap-0.5 sm:gap-1">
            <button
              type="button"
              onClick={() => setShowTuner(!showTuner)}
              className="ui-btn ui-btn-quiet"
              aria-pressed={showTuner}
              aria-label={t.tuner}
            >
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
                <path d="M4 18a8 8 0 1 1 16 0" /><path d="M12 18 15.5 10.5" /><circle cx="12" cy="18" r="1.2" fill="currentColor" />
              </svg>
              <span className="hidden sm:inline">{t.tuner}</span>
            </button>
            <SongLibrary
              onLoadSong={handleLoadFromLibrary}
              currentTitle={result?.title}
              currentArtist={result?.artist}
              currentInputText={currentInputRef.current || undefined}
              currentSourceUrl={currentSourceRef.current || undefined}
              currentAnalysis={result}
            />
            <UserMenu />
            <SettingsBar />
          </nav>
        </div>
      </header>

      <main id="main" className="pb-24">
        {/* Landing: the oxide cover holds the promise and the form; the stripes explain the colours */}
        {!hasResult && (
          <section aria-labelledby="landing-title" className="min-h-[calc(100svh-3.5rem)]" style={{ backgroundColor: 'var(--color-cover)' }}>
            <div className="mx-auto max-w-[76rem] px-4 sm:px-6 pt-5 sm:pt-10 pb-10 grid gap-x-14 gap-y-7 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] items-start">
              <div className="cover lg:pt-4">
                <h1 id="landing-title" className="display text-[2.75rem] sm:text-[4.4rem] lg:text-[5rem] max-w-[14ch]" style={{ textWrap: 'balance' }}>
                  {t.tagline}
                </h1>
                <p className="mt-4 text-base sm:text-lg leading-relaxed max-w-[46ch]" style={{ color: 'var(--color-on-cover-muted)' }}>
                  {t.heroLead}
                </p>
                <dl className="hidden lg:block mt-8 space-y-2.5">{legend}</dl>
              </div>
              <div>{renderWorkspace()}</div>
              <dl className="cover lg:hidden space-y-2.5">{legend}</dl>
            </div>
          </section>
        )}

        {showTuner && (
          <div
            role="dialog"
            aria-label={t.tuner}
            className="fixed z-50 top-16 inset-x-2 sm:inset-x-auto sm:end-4 sm:w-[420px] max-h-[calc(100svh-5rem)] overflow-y-auto rounded-[18px]"
            style={{ boxShadow: 'var(--shadow-lg, 0 12px 40px rgb(0 0 0 / .45))' }}
          >
            <Suspense fallback={<p className="label p-6" style={{ backgroundColor: 'var(--color-surface)' }}>{t.loadingTuner}</p>}>
              <Tuner />
            </Suspense>
          </div>
        )}

        {error && (
          <div className="mx-auto max-w-[76rem] px-4 sm:px-6">
            <div
              role="alert"
              className="mt-6 rounded-[var(--radius-2xl)] border px-4 py-3 text-sm"
              style={{
                borderColor: 'color-mix(in srgb, var(--color-diminished) 45%, var(--color-border))',
                backgroundColor: 'color-mix(in srgb, var(--color-diminished) 7%, var(--color-surface))',
              }}
            >
              <strong className="font-semibold" style={{ color: 'var(--color-diminished)' }}>Couldn’t analyze this sheet.</strong>{' '}
              {error}
            </div>
          </div>
        )}

        {showSplitter && result?.pairs && (
          <div className="mx-auto max-w-[76rem] px-4 sm:px-6 mt-8">
            <SectionSplitter
              pairs={result.pairs}
              title={result.title}
              artist={result.artist}
              onSubmit={handleSegmentedSubmit}
              onSkip={handleSkipSegmentation}
            />
          </div>
        )}

        {result && !showSplitter && (
          <AnalysisView
            result={result}
            inputOpen={inputOpen}
            onToggleInput={() => setInputOpen(o => !o)}
            inputSlot={<div hidden={!inputOpen} className="max-w-[56rem]">{renderWorkspace()}</div>}
          />
        )}
      </main>

      <SheetUpload
        isOpen={showSheetUpload}
        onClose={() => setShowSheetUpload(false)}
        onScanComplete={handleScanComplete}
      />
    </div>
  );

  function renderWorkspace() {
    return (
      <div
        className="rounded-[var(--radius-3xl)] p-4 sm:p-6"
        style={{ backgroundColor: 'var(--color-surface)', boxShadow: '0 18px 40px -24px rgba(18, 33, 39, 0.35)' }}
      >
        <div className="seg mb-5 w-full sm:w-auto" role="tablist" aria-label={t.inputLabel}>
          {tabs.map(tab => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              id={`tab-${tab.id}`}
              aria-controls={`panel-${tab.id}`}
              aria-selected={inputMode === tab.id}
              className="flex-1 sm:flex-none"
              onClick={() => setInputMode(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div role="tabpanel" id={`panel-${inputMode}`} aria-labelledby={`tab-${inputMode}`}>
          {inputMode === 'paste' && (
            <InputForm
              onAnalyze={handleAnalyze}
              loading={loading}
              sampleInput={SAMPLE_INPUT}
              externalText={scannedText}
              extraActions={
                <button type="button" onClick={() => setShowSheetUpload(true)} className="ui-btn ui-btn-quiet">
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <path d="M3 7V5a2 2 0 0 1 2-2h2" /><path d="M17 3h2a2 2 0 0 1 2 2v2" /><path d="M21 17v2a2 2 0 0 1-2 2h-2" /><path d="M7 21H5a2 2 0 0 1-2-2v-2" /><path d="M7 12h10" />
                  </svg>
                  {t.scanSheet}
                </button>
              }
            />
          )}
          {inputMode === 'lyrics' && (
            <div>
              <p className="text-sm mb-4" style={{ color: 'var(--color-neutral)' }}>{t.lyricsFirstDesc}</p>
              <LyricsChordEditor onComplete={handleLyricsComplete} />
            </div>
          )}
          {inputMode === 'search' && <SongSearch onSongSelected={handleSongSelected} />}
        </div>
      </div>
    );
  }
}

export default function App() {
  return (
    <AuthProvider>
      <SettingsProvider>
        <AppContent />
      </SettingsProvider>
    </AuthProvider>
  );
}
