import { useState, useEffect, useRef } from 'react';
import type { SearchResult, AnalysisResult } from '../types';
import { searchSongs, fetchSheet } from '../api';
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
    if (value.trim()) {
      searchTimeoutRef.current = setTimeout(() => handleSearch(value), 500);
    } else {
      latestSearchRef.current++;
      setBySource({});
    }
  };

  const sources = Object.keys(bySource) as Source[];
  const results = sources.flatMap(s => (Array.isArray(bySource[s]) ? bySource[s] as SearchResult[] : []));
  const pending = sources.filter(s => bySource[s] === null);
  const failed = sources.filter(s => bySource[s] === 'failed');
  const loading = pending.length > 0;
  const finished = sources.length > 0 && !loading;

  const handleSelectResult = async (result: SearchResult) => {
    setFetchingSheet(true);
    setError(null);

    try {
      const analysis = await fetchSheet(result.url);

      if (onSongSelected) {
        onSongSelected(analysis, result.url);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch chord sheet. Please try again.');
    } finally {
      setFetchingSheet(false);
    }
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
          placeholder="Search for songs..."
          value={query}
          onChange={(e) => handleQueryChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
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

        <button onClick={() => handleSearch()} disabled={fetchingSheet || !query.trim()}>
          {loading ? 'Searching...' : 'Search'}
        </button>
      </div>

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
  result: SearchResult;
  onSelect: (result: SearchResult) => void;
  loading: boolean;
}

function SearchResultItem({ result, onSelect, loading }: SearchResultItemProps) {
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

      <p className="artist">{result.artist}</p>

      {result.rating > 0 && (
        <div className="rating">
          <span className="stars">{'★'.repeat(Math.round(result.rating))}</span>
          <span className="rating-value">
            {result.rating.toFixed(1)} ({result.rating_count} votes)
          </span>
        </div>
      )}
    </div>
  );
}
