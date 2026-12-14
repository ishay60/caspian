import { useState, useEffect, useRef } from 'react';
import type { SearchResult, AnalysisResult } from '../types';
import { searchSongs, fetchSheet } from '../api';
import { applySheetChoice, setSheetChoice, sheetLinkSource, songKey, type ChosenResult } from '../lib/sheetChoice';
import { useTranslations } from '../lib/settingsContext';
import type { Translations } from '../lib/i18n';
import './SongSearch.css';

interface SongSearchProps {
  onSongSelected?: (analysis: AnalysisResult, sourceUrl: string) => void;
}

type Source = 'ug' | 'tab4u';
const SOURCE_NAME: Record<Source, string> = { ug: 'Ultimate Guitar', tab4u: 'Tab4u' };
const HEBREW = /[\u0590-\u05FF]/;

/** Per source: null = still searching, 'failed', or its results. */
type BySource = Partial<Record<Source, SearchResult[] | null | 'failed'>>;

export function SongSearch({ onSongSelected }: SongSearchProps) {
  const t = useTranslations();
  const [query, setQuery] = useState('');
  const [source, setSource] = useState<'all' | Source>('all');
  const [bySource, setBySource] = useState<BySource>({});
  const [fetchingSheet, setFetchingSheet] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const searchTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latestSearchRef = useRef(0);

  // Each source is asked on its own and shown as soon as it answers, so a slow
  // Tab4u never hides Ultimate Guitar's results. Hebrew queries list Tab4u first.
  const handleSearch = (text: string = query, from: 'all' | Source = source) => {
    if (searchTimeoutRef.current) clearTimeout(searchTimeoutRef.current);
    const searchId = ++latestSearchRef.current;
    if (!text.trim()) { setBySource({}); return; }
    if (sheetLinkSource(text)) { setBySource({}); return; } // a link opens on Enter, it isn't searched

    let sources: Source[] = from === 'all' ? ['ug', 'tab4u'] : [from];
    if (HEBREW.test(text)) sources = [...sources].reverse();
    setError(null);
    setBySource(Object.fromEntries(sources.map(s => [s, null])));
    for (const s of sources) {
      searchSongs(text, s).then(
        // A site that didn't answer is said so, not shown as "no results"
        // (live 13 Dec 2026: UG blocked the server for ~10 minutes).
        r => (r.unavailable?.includes(s) && r.results.length === 0 ? 'failed' as const : r.results),
        () => 'failed' as const,
      ).then(answer => {
        if (searchId !== latestSearchRef.current) return; // a newer search owns the results
        setBySource(prev => ({ ...prev, [s]: answer }));
      });
    }
  };

  const handleQueryChange = (value: string) => {
    setQuery(value);
    if (searchTimeoutRef.current) clearTimeout(searchTimeoutRef.current);
    if (value.trim() && !sheetLinkSource(value)) {
      searchTimeoutRef.current = setTimeout(() => handleSearch(value), 500);
    } else {
      latestSearchRef.current++;
      setBySource({});
    }
  };

  // Songs that match what was typed come first, whichever site found them, so one
  // site's loose matches don't sit above the other's exact song.
  const sources = Object.keys(bySource) as Source[];
  // Ties keep a fixed site order (the order the sites are asked in), never the
  // order their answers arrived, so the list doesn't reshuffle between searches.
  // Equally good matches: a chord sheet before another site's tab-only page, unless
  // a tab was asked for (live sweep 13 Dec 2026: יש לי סיכוי showed UG's tab first).
  const wantsTab = TAB_WORDS.test(query);
  const tabOnly = (r: SearchResult) => (!wantsTab && r.kind === 'tab' ? 1 : 0);
  const results: ChosenResult[] = sources.filter(s => Array.isArray(bySource[s]))
    .flatMap(s => bySource[s] as SearchResult[])
    .map((r, i) => ({ r, i }))
    .sort((a, b) => ((b.r.match ?? 0) - (a.r.match ?? 0)) || (tabOnly(a.r) - tabOnly(b.r)) || (a.i - b.i))
    .map(({ r }) => r)
    .map(applySheetChoice);
  const link = sheetLinkSource(query);
  const pending = sources.filter(s => bySource[s] === null);
  const failed = sources.filter(s => bySource[s] === 'failed');
  const loading = pending.length > 0;
  const finished = sources.length > 0 && !loading;
  // Whether the song searched for has a tab: only the results that match the
  // query best count, so an unrelated song's tab doesn't hide the note.
  const best = Math.max(0, ...results.map(r => r.match ?? 0));
  const anyTab = results.some(r => (best === 0 || (r.match ?? 0) === best)
    && (r.kind === 'tab' || (r.tabs?.length ?? 0) > 0));
  // Not when UG didn't answer: "UG has no tab page" would be a guess (live 13 Dec 2026).
  const noTabNoteShown = finished && results.length > 0 && !anyTab && bySource.ug !== 'failed';
  // No tab page, but Guitar Pro files on UG: the note says how to open one here.
  const gpOnly = noTabNoteShown && results.some(r => (best === 0 || (r.match ?? 0) === best) && (r.gp_files?.length ?? 0) > 0);

  /** Open a sheet. `remember` makes it the user's pick for its song. */
  const openSheet = async (url: string, remember: { source: string; artist?: string; title?: string } | null) => {
    setFetchingSheet(true);
    setError(null);

    try {
      let analysis = await fetchSheet(url);
      // The search said a Tab4u sheet would show its tab if it had one: say so when it hasn't.
      if (noTabNoteShown && !(analysis.tabs?.length)) analysis = { ...analysis, no_tab_found: true };
      if (remember) {
        const artist = remember.artist ?? analysis.artist;
        const title = remember.title ?? analysis.title;
        if (artist || title) setSheetChoice(songKey(remember.source, artist, title), url);
      }

      if (onSongSelected) {
        onSongSelected(analysis, url);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t.ssFetchFailed);
    } finally {
      setFetchingSheet(false);
    }
  };

  // Opening a tab never replaces the user's pick of chord sheet for the song.
  const handleSelectResult = (result: SearchResult, isOtherVersion = false) =>
    openSheet(result.url, isOtherVersion && result.kind !== 'tab' ? result : null);

  const handleSubmit = () => {
    if (link) openSheet(query.trim(), { source: link });
    else handleSearch();
  };

  // Cleanup timeout on unmount
  useEffect(() => {
    return () => {
      if (searchTimeoutRef.current) {
        clearTimeout(searchTimeoutRef.current);
      }
    };
  }, []);

  return (
    <div className="song-search">
      <div className="search-bar">
        <input
          type="text"
          placeholder={t.ssPlaceholder}
          aria-label={t.ssAria}
          value={query}
          onChange={(e) => handleQueryChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
          disabled={fetchingSheet}
        />

        <select
          aria-label={t.ssSourceLabel}
          value={source}
          onChange={(e) => {
            const next = e.target.value as 'all' | Source;
            setSource(next);
            if (query.trim()) handleSearch(query, next);
          }}
          disabled={fetchingSheet}
        >
          <option value="all">{t.ssAllSources}</option>
          <option value="ug">Ultimate Guitar</option>
          <option value="tab4u">{t.ssTab4uHebrew}</option>
        </select>

        <button onClick={handleSubmit} disabled={fetchingSheet || !query.trim()}>
          {link ? t.ssOpen : loading ? t.ssSearching : t.ssSearch}
        </button>
      </div>

      {link ? (
        <p className="search-hint">{t.ssOpenHint.replace('{site}', link === 'tab4u' ? 'Tab4u' : 'Ultimate Guitar')}</p>
      ) : (
        <p className="search-hint">{t.ssLinkHint}</p>
      )}

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠</span>
          <p>{error}</p>
          <button onClick={() => setError(null)}>{t.ssDismiss}</button>
        </div>
      )}

      {loading && results.length === 0 && (
        <div className="loading-indicator">
          <div className="spinner"></div>
          <p>{t.ssSearchingSheets}</p>
        </div>
      )}

      {fetchingSheet && (
        <div className="loading-overlay">
          <div className="spinner"></div>
          <p>{t.ssFetching}</p>
        </div>
      )}

      {results.length > 0 && (
        <>
          <div className="results-header">
            <p className="results-count">
              {(results.length === 1 ? t.ssFoundOne : t.ssFoundMany).replace('{n}', String(results.length))}
            </p>
          </div>
          {noTabNoteShown && (
            <p className="no-results-hint" data-testid="no-tab-note" style={{ marginBottom: 12 }}>
              {gpOnly ? t.ssNoTabNoteGp : t.ssNoTabNote}
            </p>
          )}

          <div className="search-results">
            {results.map((result, index) => (
              <SearchResultItem
                key={`${result.source}-${result.url}-${index}`}
                result={result}
                onSelect={handleSelectResult}
                loading={fetchingSheet}
              />
            ))}
          </div>
        </>
      )}

      {results.length > 0 && pending.map(s => (
        <p key={s} className="no-results-hint">{t.ssStillSearching.replace('{site}', SOURCE_NAME[s])}</p>
      ))}

      {failed.length > 0 && failed.length < sources.length && failed.map(s => (
        <p key={s} className="no-results-hint">{t.ssSiteNoAnswer.replace('{site}', SOURCE_NAME[s])}</p>
      ))}

      {finished && failed.length === sources.length && (
        <div className="no-results">
          <p>{t.ssSitesNoAnswer}</p>
        </div>
      )}

      {/* With a site that didn't answer, its note says it all: "no results" would read as "no such song". */}
      {finished && results.length === 0 && failed.length === 0 && (
        <div className="no-results">
          <p>{t.ssNoResults.replace('{q}', query)}</p>
          <p className="no-results-hint">{t.ssTryDifferent}</p>
        </div>
      )}
    </div>
  );
}

interface SearchResultItemProps {
  result: ChosenResult;
  onSelect: (result: SearchResult, isOtherVersion?: boolean) => void;
  loading: boolean;
}

const versionName = (r: SearchResult, t: Translations) => (r.version ? t.ssVersion.replace('{n}', String(r.version)) : r.title);
/** "Solo · ver 2", "Whole song · ver 7": what a tab page covers. */
/** A tab's part ("solo") in the app's language, where the translation names it; UG's word otherwise. */
const partName = (part: string, t: Translations) => {
  const named = new Map(t.ssTabParts.split('|').filter(Boolean).map(pair => pair.split('=') as [string, string]));
  return named.get(part) ?? part[0].toUpperCase() + part.slice(1);
};
const tabName = (r: SearchResult, t: Translations) => {
  const part = r.part ? partName(r.part, t) : t.ssWholeSong;
  return r.version ? `${part} · ${t.ssTabVersion.replace('{n}', String(r.version))}` : part;
};
const TABS_SHOWN = 3;
/** Words that ask for a tab, as the server reads them (sources/base.py _PART_WORDS, _KIND_WORDS). */
const TAB_WORDS = /\b(tabs?|solo|intro|outro|riff)\b/i;

function Rating({ result }: { result: SearchResult }) {
  const t = useTranslations();
  if (result.rating <= 0) return null;
  return (
    <div className="rating">
      <span className="stars">{'★'.repeat(Math.round(result.rating))}</span>
      <span className="rating-value">
        {result.rating.toFixed(1)} ({t.ssVotes.replace('{n}', result.rating_count.toLocaleString())})
      </span>
    </div>
  );
}

function SearchResultItem({ result, onSelect, loading }: SearchResultItemProps) {
  const t = useTranslations();
  const [showVersions, setShowVersions] = useState(false);
  const [showAllTabs, setShowAllTabs] = useState(false);
  const others = result.versions ?? [];
  const tabs = result.tabs ?? [];
  const gpFiles = result.gp_files ?? [];
  const isTab = result.kind === 'tab';
  const sourceBadge = result.source === 'ultimate_guitar' ? 'UG' : 'T4U';
  const sourceBadgeColor = result.source === 'ultimate_guitar' ? 'blue' : 'green';

  return (
    <div
      className="search-result-item"
      onClick={() => !loading && onSelect(result)}
      style={{ cursor: loading ? 'wait' : 'pointer' }}
    >
      <div className="result-header">
        <h3>{result.title}</h3>
        <span className={`source-badge ${sourceBadgeColor}`}>
          {sourceBadge}
        </span>
      </div>

      <p className="artist">
        {result.artist}
        {isTab
          ? <span className="version-name"> · {t.ssTab}, {tabName(result, t).toLowerCase()}</span>
          : result.version ? <span className="version-name"> · {versionName(result, t)}</span> : null}
        {result.picked && <span className="picked-badge">{t.ssYourVersion}</span>}
        {result.kind === 'lyrics' && (
          <span className="no-chords-badge" data-testid="no-chords" title={t.ssOnlyWords}>
            No chords · ללא אקורדים
          </span>
        )}
      </p>

      <Rating result={result} />

      {tabs.length > 0 && (
        <div className="tab-versions" onClick={e => e.stopPropagation()} data-testid="tab-versions">
          <p className="tab-versions-title">{isTab ? t.ssMoreTabs : t.ssWithTab}</p>
          <ul className="versions-list">
            {(showAllTabs ? tabs : tabs.slice(0, TABS_SHOWN)).map(v => (
              <li key={v.url}>
                <button type="button" disabled={loading} onClick={() => onSelect(v, true)} data-testid="tab-version">
                  <span className="version-name">{tabName(v, t)}</span>
                  <Rating result={v} />
                </button>
              </li>
            ))}
          </ul>
          {tabs.length > TABS_SHOWN && (
            <button
              type="button" className="versions-toggle" aria-expanded={showAllTabs}
              onClick={() => setShowAllTabs(v => !v)}
            >{showAllTabs ? t.ssFewerTabs : (tabs.length - TABS_SHOWN === 1 ? t.ssMoreTabOne : t.ssMoreTabMany).replace('{n}', String(tabs.length - TABS_SHOWN))}</button>
          )}
        </div>
      )}

      {gpFiles.length > 0 && (
        <div className="tab-versions" onClick={e => e.stopPropagation()} data-testid="gp-files">
          <p className="tab-versions-title">{t.ssGpTitle}</p>
          <ul className="versions-list">
            {gpFiles.map((v, i) => (
              <li key={v.url}>
                <a href={v.url} target="_blank" rel="noopener noreferrer" data-testid="gp-file">
                  <span className="version-name">{t.ssGpFile.replace('{n}', String(i + 1))} ↗</span>
                  <Rating result={v} />
                </a>
              </li>
            ))}
          </ul>
          <p className="gp-hint">{t.ssGpHint}</p>
        </div>
      )}

      {others.length > 0 && (
        <div className="versions" onClick={e => e.stopPropagation()}>
          <button
            type="button"
            className="versions-toggle"
            aria-expanded={showVersions}
            onClick={() => setShowVersions(v => !v)}
          >
            {showVersions ? t.ssHideVersions : (others.length === 1 ? t.ssOtherOne : t.ssOtherMany).replace('{n}', String(others.length))}
          </button>
          {showVersions && (
            <ul className="versions-list">
              {others.map(v => (
                <li key={v.url}>
                  <button type="button" disabled={loading} onClick={() => onSelect(v, true)}>
                    <span className="version-name">{versionName(v, t)}</span>
                    <Rating result={v} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
