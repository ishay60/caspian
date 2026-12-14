import { useState, useRef, useEffect, lazy, Suspense } from 'react';
import type { AnalysisResult } from './types';
import { analyzeChords, fetchSheet, fetchSent } from './api';
import { SendToCaspianPage } from './components/SendToCaspianPage';
import { readSharedLaunch, isSite, looksLikeSheet } from './lib/sendToCaspian';
import { SettingsProvider, useSettings } from './lib/settingsContext';
import { AuthProvider } from './lib/authContext';
import { InputForm } from './components/InputForm';
import { AnalysisView } from './components/AnalysisView';
import { SectionSplitter } from './components/SectionSplitter';
import { SettingsBar } from './components/SettingsBar';
import { SongLibrary } from './components/SongLibrary';
import { UserMenu } from './components/UserMenu';
import { colourKeyEntries } from './lib/chordColor';
import { learnAnchor } from './lib/learnContent';
import { replaceStaff } from './lib/tabEdit';
import { FunctionMark } from './components/FunctionMark';
import { SongSearch } from './components/SongSearch';
import { SheetUpload } from './components/SheetUpload';
import { SongTitleContext } from './lib/songTitle';
import { gridStarts, notesToTab } from './lib/audioNotes';
import { AudioRecordButton } from './components/AudioRecordButton';
import { RecordingRhythmContext, type RecordingRhythm } from './lib/recordingRhythm';

const TabPlayer = lazy(() => import('./components/TabPlayer'));
const GP_FILES = '.gp3,.gp4,.gp5,.gpx,.gp';
const LearnPage = lazy(() => import('./components/LearnPage').then(m => ({ default: m.LearnPage })));
const Tuner = lazy(() => import('./components/Tuner').then(m => ({ default: m.Tuner })));

function AppContent() {
  const { t } = useSettings();
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSplitter, setShowSplitter] = useState(false);
  const [showTuner, setShowTuner] = useState(false);
  // The Learn page opens at #learn, or at one topic: #learn-borrowed.
  const learnFromHash = () => {
    const m = /^#learn(?:-([\w-]+))?$/.exec(window.location.hash);
    return m ? (m[1] ?? '') : null;
  };
  const [learnTopic, setLearnTopic] = useState<string | null>(learnFromHash);
  useEffect(() => {
    const onHash = () => setLearnTopic(learnFromHash());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  // How to install "Send to Caspian" opens at #send-to-caspian.
  const [openingSent, setOpeningSent] = useState(false);
  // An error on the start page shows under the tall cover; bring it into view
  // (a shared Ultimate Guitar link on a phone showed nothing, 14 Dec 2026).
  const errorRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (error && !result) errorRef.current?.scrollIntoView?.({ block: 'center' });
  }, [error, result]);
  const [showSendHelp, setShowSendHelp] = useState(() => window.location.hash === '#send-to-caspian');
  useEffect(() => {
    const onHash = () => setShowSendHelp(window.location.hash === '#send-to-caspian');
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const closeSendHelp = () => {
    history.replaceState(null, '', window.location.pathname + window.location.search);
    setShowSendHelp(false);
  };
  const closeLearn = () => {
    history.replaceState(null, '', window.location.pathname + window.location.search);
    setLearnTopic(null);
  };
  const [inputMode, setInputMode] = useState<'paste' | 'search'>('search');
  const [showSheetUpload, setShowSheetUpload] = useState(false);
  const [pasteText, setPasteText] = useState('');
  // The paste box holds a fetched sheet for the user to correct.
  const [editingSheet, setEditingSheet] = useState(false);
  const [inputOpen, setInputOpen] = useState(false);
  const [gpFile, setGpFile] = useState<{ name: string; data: Uint8Array } | null>(null);
  const gpInputRef = useRef<HTMLInputElement>(null);

  // Notes from a recording (beta): read in the browser, written as a tab, then analysed like a pasted tab.
  const audioInputRef = useRef<HTMLInputElement>(null);
  const [audioStatus, setAudioStatus] = useState<{ pct: number } | { message: string } | null>(null);
  // The timing heard in the recording, kept for the tab written from it (dropped once that text is edited).
  const [recording, setRecording] = useState<{ text: string; rhythm: RecordingRhythm } | null>(null);
  async function openAudioFile(file: Blob | undefined) {
    if (!file) return;
    setAudioStatus({ pct: 0 });
    try {
      const { transcribeAudio } = await import('./lib/audioTranscribe');
      const { notes, bpm, steps, cut } = await transcribeAudio(file, pct => setAudioStatus({ pct }));
      const tab = notesToTab(notes, { steps });
      if (!tab) { setAudioStatus({ message: t.audioNoNotes }); return; }
      setRecording(bpm && steps ? { text: tab, rhythm: { bpm, starts: gridStarts(steps) } } : null);
      setAudioStatus(cut ? { message: t.audioCut } : null);
      setPasteText(tab);
      await handleAnalyze(tab);
    } catch (e) {
      console.error(e);
      setAudioStatus({ message: t.audioFailed });
    }
  }

  async function openGpFile(file: File | undefined) {
    if (!file) return;
    setGpFile({ name: file.name, data: new Uint8Array(await file.arrayBuffer()) });
  }
  const currentInputRef = useRef<string>('');
  const currentSourceRef = useRef<string>(''); // set when the song came from search

  useEffect(() => {
    if (!showTuner) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setShowTuner(false); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [showTuner]);

  // A song sent from the user's browser ("Send to Caspian": /#send=<key>), or
  // shared from a phone's share sheet (/?share_text=...). Read once, on opening.
  useEffect(() => {
    const sent = /^#send=([\w-]+)$/.exec(window.location.hash)?.[1];
    const shared = readSharedLaunch(window.location.search);
    if (!sent && !shared) return;
    history.replaceState(null, '', window.location.pathname);
    void (async () => {
      setOpeningSent(true);
      setLoading(true);
      setError(null);
      try {
        if (sent) {
          const page = await fetchSent(sent);
          if (page.analysis) {
            // The user's copy of the page: kept and reopened as text, never re-fetched from the site.
            handleSongSelected(page.analysis, '');
            currentInputRef.current = page.input_text;
            setPasteText(page.input_text);
          } else {
            await handleAnalyze(page.input_text);
          }
        } else if (shared) {
          if (looksLikeSheet(shared.text)) await handleAnalyze(shared.text);
          else if (isSite(shared.url, 'tab4u.com')) handleSongSelected(await fetchSheet(shared.url), shared.url);
          else if (isSite(shared.url, 'ultimate-guitar.com')) setError(t.sendUgLinkOnly);
          else setError(t.sendNothing);
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Unknown error');
      } finally {
        setLoading(false);
        setOpeningSent(false);
      }
    })();
    // Runs once, when Caspian opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleAnalyze(text: string) {
    currentInputRef.current = text;
    setPasteText(text); // what "Edit input" shows
    setEditingSheet(false);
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
    setEditingSheet(false);
    setResult(analysis);
    setInputOpen(false);
    setShowSplitter(false);
    setError(null);
    // Open the song at its title, not at the scroll position of the search list.
    window.scrollTo({ top: 0 });
  }

  // "Correct this sheet": the fetched sheet goes into the paste box as text.
  // Analyzing it makes it the user's own song (saved as text, not the site's link).
  function handleEditSheet() {
    if (!result?.sheet_text) return;
    setPasteText(result.sheet_text);
    setEditingSheet(true);
    setInputMode('paste');
    setInputOpen(true);
  }

  // A tab staff edited on the sheet goes back into the song's text, which is
  // analyzed again (a fetched sheet then becomes the user's own text, as with "Correct this sheet").
  function sourceText(): string {
    return currentInputRef.current || result?.sheet_text || '';
  }
  function handleEditStaff(lines: string[], text: string) {
    const next = replaceStaff(sourceText(), lines, text);
    if (next === null) { setError(t.tabEditNotFound); return; }
    setPasteText(next);
    handleAnalyze(next);
  }

  function handleScanComplete(inputText: string) {
    setPasteText(inputText);
    setInputMode('paste');
    setShowSheetUpload(false);
  }

  const functions = colourKeyEntries(t);
  const hasResult = Boolean(result);
  const legend = functions.map(f => (
    <li key={f.id} className="grid grid-cols-[2.25rem_1fr] gap-x-3 items-baseline">
      <span aria-hidden className="block h-[0.9rem] w-9 translate-y-[2px]" style={{ backgroundColor: f.color }} />
      <div className="text-[0.9375rem] leading-snug">
        <strong className="inline-flex items-center gap-1.5 font-semibold"><FunctionMark fn={f.id} size={10} /><a href={learnAnchor(f.id)} className="underline decoration-1 underline-offset-2" style={{ color: 'inherit' }}>{f.name}</a>.</strong>
        <span style={{ color: 'var(--color-on-cover-muted)' }}> {f.def}</span>
      </div>
    </li>
  ));
  const tabs = [
    { id: 'search' as const, label: t.searchOnline },
    { id: 'paste' as const, label: t.pasteText },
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
            <a href="#learn" className="ui-btn ui-btn-quiet no-underline" aria-label={t.learn} aria-current={learnTopic !== null ? 'page' : undefined}>
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" />
              </svg>
              <span className="hidden sm:inline">{t.learn}</span>
            </a>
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
                <ul className="hidden lg:block mt-8 space-y-2.5">{legend}</ul>
              </div>
              <div>{renderWorkspace()}</div>
              <ul className="cover lg:hidden space-y-2.5">{legend}</ul>
            </div>
          </section>
        )}

        {learnTopic !== null && (
          <div className="fixed inset-x-0 top-14 bottom-0 z-30 overflow-y-auto" style={{ backgroundColor: 'var(--color-bg)' }}>
            <Suspense fallback={null}>
              <LearnPage focus={learnTopic || undefined} onClose={closeLearn} />
            </Suspense>
          </div>
        )}

        {showSendHelp && (
          <div className="fixed inset-x-0 top-14 bottom-0 z-30 overflow-y-auto" style={{ backgroundColor: 'var(--color-bg)' }}>
            <SendToCaspianPage onClose={closeSendHelp} />
          </div>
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

        {openingSent && (
          <p role="status" className="fixed z-50 top-16 inset-x-4 mx-auto max-w-md rounded-[var(--radius-2xl)] px-4 py-3 text-sm text-center" style={{ backgroundColor: "var(--color-surface)", boxShadow: "0 12px 30px -12px rgb(0 0 0 / .4)" }} data-testid="send-opening">{t.sendOpening}</p>
        )}

        {error && (
          <div className="mx-auto max-w-[76rem] px-4 sm:px-6">
            <div
              role="alert"
              ref={errorRef}
              dir="auto"
              className="mt-6 rounded-[var(--radius-2xl)] border px-4 py-3 text-sm scroll-mt-20"
              style={{
                borderColor: 'color-mix(in srgb, var(--color-diminished) 45%, var(--color-border))',
                backgroundColor: 'color-mix(in srgb, var(--color-diminished) 7%, var(--color-surface))',
              }}
            >
              <strong className="font-semibold" style={{ color: 'var(--color-diminished)' }}>{t.analyzeErrorTitle}</strong>{' '}
              {error}
            </div>
          </div>
        )}

        {gpFile && (
          <section className="mx-auto max-w-[76rem] px-4 sm:px-6 mt-8" aria-label={gpFile.name} data-testid="gp-file">
            <div className="flex items-center gap-3 mb-2">
              <h2 className="text-base font-semibold" dir="auto">{gpFile.name}</h2>
              <button type="button" className="text-xs underline" onClick={() => setGpFile(null)}>{t.gpClose}</button>
            </div>
            <Suspense fallback={<p className="text-xs">{t.tabLoading}</p>}>
              <TabPlayer file={gpFile.data} />
            </Suspense>
          </section>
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
          <SongTitleContext.Provider value={result.title ?? ''}>
          <RecordingRhythmContext.Provider value={recording && recording.text === pasteText ? recording.rhythm : null}>
            <AnalysisView
              result={result}
              inputOpen={inputOpen}
              onToggleInput={() => setInputOpen(o => !o)}
              onEditSheet={result.sheet_text && currentSourceRef.current ? handleEditSheet : undefined}
              onEditStaff={sourceText() ? handleEditStaff : undefined}
              inputSlot={<div hidden={!inputOpen} className="max-w-[56rem]">{renderWorkspace()}</div>}
            />
          </RecordingRhythmContext.Provider>
          </SongTitleContext.Provider>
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
          {inputMode === 'paste' && editingSheet && (
            <p className="mb-3 text-sm leading-relaxed" dir="auto" data-testid="edit-sheet-hint" style={{ color: 'var(--color-text-secondary)' }}>
              {t.editSheetHint}
            </p>
          )}
          {inputMode === 'paste' && (
            <InputForm
              onAnalyze={handleAnalyze}
              loading={loading}
              text={pasteText}
              onTextChange={setPasteText}
              extraActions={
                <>
                <button type="button" onClick={() => setShowSheetUpload(true)} className="ui-btn ui-btn-quiet">
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <path d="M3 7V5a2 2 0 0 1 2-2h2" /><path d="M17 3h2a2 2 0 0 1 2 2v2" /><path d="M21 17v2a2 2 0 0 1-2 2h-2" /><path d="M7 21H5a2 2 0 0 1-2-2v-2" /><path d="M7 12h10" />
                  </svg>
                  {t.scanSheet}
                </button>
                  <button type="button" onClick={() => gpInputRef.current?.click()} className="ui-btn ui-btn-quiet" data-testid="gp-open">
                    {t.gpOpen}
                  </button>
                  <input
                    ref={gpInputRef} type="file" accept={GP_FILES} hidden data-testid="gp-input"
                    onChange={e => { void openGpFile(e.target.files?.[0]); e.target.value = ''; }}
                  />
                  <button
                    type="button" onClick={() => audioInputRef.current?.click()} className="ui-btn ui-btn-quiet"
                    data-testid="audio-open" title={t.audioCredit} disabled={audioStatus !== null && 'pct' in audioStatus}
                  >
                    {t.audioOpen} <span className="text-xs uppercase tracking-wide" style={{ color: 'var(--color-accent)' }}>{t.beta}</span>
                  </button>
                  <input
                    ref={audioInputRef} type="file" accept="audio/*" hidden data-testid="audio-input"
                    onChange={e => { void openAudioFile(e.target.files?.[0]); e.target.value = ''; }}
                  />
                  <AudioRecordButton
                    onClip={clip => void openAudioFile(clip)}
                    disabled={audioStatus !== null && 'pct' in audioStatus}
                  />
                  {audioStatus && (
                    <p className="basis-full text-sm" dir="auto" role="status" data-testid="audio-status" style={{ color: 'var(--color-text-secondary)' }}>
                      {'pct' in audioStatus ? t.audioWorking.replace('{pct}', String(audioStatus.pct)) : audioStatus.message}
                    </p>
                  )}
                  <p className="basis-full text-xs" dir="auto" style={{ color: 'var(--color-neutral)' }}>{t.audioHelp}</p>
                  <p className="basis-full text-xs" dir="auto" style={{ color: 'var(--color-neutral)' }}>{t.recHelp}</p>
                </>
              }
            />
          )}
          {inputMode === 'search' && <SongSearch onSongSelected={handleSongSelected} />}
          <p className="mt-4 text-sm" dir="auto" data-testid="send-hint" style={{ color: 'var(--color-text-secondary)' }}>
            {t.sendNavHint}{' '}
            <a href="#send-to-caspian" className="underline">{t.sendNavLink}</a>
          </p>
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
