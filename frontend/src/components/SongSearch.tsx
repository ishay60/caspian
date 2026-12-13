import { useState, useEffect, useRef } from 'react';
import type { SearchResult, AnalysisResult } from '../types';
import { searchSongs, fetchSheet } from '../api';
import { applySheetChoice, setSheetChoice, sheetLinkSource, songKey, type ChosenResult } from '../lib/sheetChoice';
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
        r => r.results,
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
  const results: ChosenResult[] = sources.filter(s => Array.isArray(bySource[s]))
    .flatMap(s => bySource[s] as SearchResult[])
    .map((r, i) => ({ r, i }))
    .sort((a, b) => ((b.r.match ?? 0) - (a.r.match ?? 0)) || (a.i - b.i))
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

  /** Open a sheet. `remember` makes it the user's pick for its song. */
  const openSheet = async (url: string, remember: { source: string; artist?: string; title?: string } | null) => {
    setFetchingSheet(true);
    setError(null);

    try {
      const analysis = await fetchSheet(url);
      if (remember) {
        const artist = remember.artist ?? analysis.artist;
        const title = remember.title ?? analysis.title;
        if (artist || title) setSheetChoice(songKey(remember.source, artist, title), url);
      }

      if (onSongSelected) {
        onSongSelected(analysis, url);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch chord sheet. Please try again.');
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
          placeholder="Search for songs, or paste a chord sheet link..."
          aria-label="Search for songs, or paste an Ultimate Guitar or Tab4u link"
          value={query}
          onChange={(e) => handleQueryChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
          disabled={fetchingSheet}
        />

        <select
          value={source}
          onChange={(e) => {
            const next = e.target.value as 'all' | Source;
            setSource(next);
            if (query.trim()) handleSearch(query, next);
          }}
          disabled={fetchingSheet}
        >
          <option value="all">All Sources</option>
          <option value="ug">Ultimate Guitar</option>
          <option value="tab4u">Tab4u (Hebrew)</option>
        </select>

        <button onClick={handleSubmit} disabled={fetchingSheet || !query.trim()}>
          {link ? 'Open' : loading ? 'Searching...' : 'Search'}
        </button>
      </div>

      {link ? (
        <p className="search-hint">Press Open to use this exact {link === 'tab4u' ? 'Tab4u' : 'Ultimate Guitar'} sheet. It becomes your version of the song.</p>
      ) : (
        <p className="search-hint">Prefer a particular version? Paste its Ultimate Guitar or Tab4u link here.</p>
      )}

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠</span>
          <p>{error}</p>
          <button onClick={() => setError(null)}>Dismiss</button>
        </div>
      )}

      {loading && results.length === 0 && (
        <div className="loading-indicator">
          <div className="spinner"></div>
          <p>Searching chord sheets...</p>
        </div>
      )}

      {fetchingSheet && (
        <div className="loading-overlay">
          <div className="spinner"></div>
          <p>Fetching and analyzing chord sheet...</p>
        </div>
      )}

      {results.length > 0 && (
        <>
          <div className="results-header">
            <p className="results-count">
              Found {results.length} result{results.length !== 1 ? 's' : ''}
            </p>
          </div>
          {finished && !anyTab && (
            <p className="no-results-hint" data-testid="no-tab-note" style={{ marginBottom: 12 }}>
              Ultimate Guitar has no tab page for this search. A Tab4u sheet shows its tab when you open it, if it has one. Guitar Pro files are not opened yet.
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
        <p key={s} className="no-results-hint">Still searching {SOURCE_NAME[s]}…</p>
      ))}

      {failed.length > 0 && failed.length < sources.length && failed.map(s => (
        <p key={s} className="no-results-hint">{SOURCE_NAME[s]} didn't answer. Try again in a moment.</p>
      ))}

      {finished && failed.length === sources.length && (
        <div className="no-results">
          <p>The song sites didn't answer. Try again in a moment.</p>
        </div>
      )}

      {finished && results.length === 0 && failed.length < sources.length && (
        <div className="no-results">
          <p>No results found for "{query}"</p>
          <p className="no-results-hint">Try a different search term or source</p>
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

const versionName = (r: SearchResult) => (r.version ? `Version ${r.version}` : r.title);
/** "Solo · ver 2", "Whole song · ver 7": what a tab page covers. */
const tabName = (r: SearchResult) => {
  const part = r.part ? r.part[0].toUpperCase() + r.part.slice(1) : 'Whole song';
  return r.version ? `${part} · ver ${r.version}` : part;
};
const TABS_SHOWN = 3;

function Rating({ result }: { result: SearchResult }) {
  if (result.rating <= 0) return null;
  return (
    <div className="rating">
      <span className="stars">{'★'.repeat(Math.round(result.rating))}</span>
      <span className="rating-value">
        {result.rating.toFixed(1)} ({result.rating_count.toLocaleString()} votes)
      </span>
    </div>
  );
}

function SearchResultItem({ result, onSelect, loading }: SearchResultItemProps) {
  const [showVersions, setShowVersions] = useState(false);
  const [showAllTabs, setShowAllTabs] = useState(false);
  const others = result.versions ?? [];
  const tabs = result.tabs ?? [];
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
          ? <span className="version-name"> · Tab, {tabName(result).toLowerCase()}</span>
          : result.version ? <span className="version-name"> · {versionName(result)}</span> : null}
        {result.picked && <span className="picked-badge">Your version</span>}
        {result.kind === 'lyrics' && (
          <span className="no-chords-badge" data-testid="no-chords" title="The site has only the words of this song">
            No chords · ללא אקורדים
          </span>
        )}
      </p>

      <Rating result={result} />

      {tabs.length > 0 && (
        <div className="tab-versions" onClick={e => e.stopPropagation()} data-testid="tab-versions">
          <p className="tab-versions-title">{isTab ? 'More tabs' : 'With tab'}</p>
          <ul className="versions-list">
            {(showAllTabs ? tabs : tabs.slice(0, TABS_SHOWN)).map(v => (
              <li key={v.url}>
                <button type="button" disabled={loading} onClick={() => onSelect(v, true)} data-testid="tab-version">
                  <span className="version-name">{tabName(v)}</span>
                  <Rating result={v} />
                </button>
              </li>
            ))}
          </ul>
          {tabs.length > TABS_SHOWN && (
            <button
              type="button" className="versions-toggle" aria-expanded={showAllTabs}
              onClick={() => setShowAllTabs(v => !v)}
            >{showAllTabs ? 'Show fewer tabs' : `${tabs.length - TABS_SHOWN} more tab${tabs.length - TABS_SHOWN !== 1 ? 's' : ''}`}</button>
          )}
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
            {showVersions ? 'Hide other versions' : `${others.length} other version${others.length !== 1 ? 's' : ''}`}
          </button>
          {showVersions && (
            <ul className="versions-list">
              {others.map(v => (
                <li key={v.url}>
                  <button type="button" disabled={loading} onClick={() => onSelect(v, true)}>
                    <span className="version-name">{versionName(v)}</span>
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
