import { useState, useEffect, useRef } from 'react';
import type { SearchResult, AnalysisResult } from '../types';
import { searchSongs, fetchSheet } from '../api';
import './SongSearch.css';

interface SongSearchProps {
  onSongSelected?: (analysis: AnalysisResult) => void;
}

export function SongSearch({ onSongSelected }: SongSearchProps) {
  const [query, setQuery] = useState('');
  const [source, setSource] = useState<'all' | 'ug' | 'tab4u'>('all');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [fetchingSheet, setFetchingSheet] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const searchTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latestSearchRef = useRef(0);

  // Takes the text explicitly: the debounced call would otherwise read `query`
  // from the previous render, one keystroke behind.
  const handleSearch = async (text: string = query) => {
    if (!text.trim()) {
      setResults([]);
      return;
    }

    setLoading(true);
    setError(null);

    const searchId = ++latestSearchRef.current;
    try {
      const response = await searchSongs(text, source);
      if (searchId !== latestSearchRef.current) return; // a newer search owns the results
      setResults(response.results);
    } catch (err) {
      if (searchId !== latestSearchRef.current) return;
      setError(err instanceof Error ? err.message : 'Search failed. Please try again.');
      setResults([]);
    } finally {
      if (searchId === latestSearchRef.current) setLoading(false);
    }
  };

  const handleQueryChange = (value: string) => {
    setQuery(value);

    // Clear existing timeout
    if (searchTimeoutRef.current) {
      clearTimeout(searchTimeoutRef.current);
    }

    // Set new timeout for debounced search
    if (value.trim()) {
      searchTimeoutRef.current = setTimeout(() => {
        handleSearch(value);
      }, 500);
    } else {
      setResults([]);
    }
  };

  const handleSelectResult = async (result: SearchResult) => {
    setFetchingSheet(true);
    setError(null);

    try {
      const analysis = await fetchSheet(result.url);

      if (onSongSelected) {
        onSongSelected(analysis);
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
          onChange={(e) => setSource(e.target.value as 'all' | 'ug' | 'tab4u')}
          disabled={fetchingSheet}
        >
          <option value="all">All Sources</option>
          <option value="ug">Ultimate Guitar</option>
          <option value="tab4u">Tab4u (Hebrew)</option>
        </select>

        <button onClick={() => handleSearch()} disabled={loading || fetchingSheet || !query.trim()}>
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

      {loading && (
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

      {!loading && results.length > 0 && (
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

      {!loading && !error && query && results.length === 0 && (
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
