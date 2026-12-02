import { afterEach, expect, test, vi } from 'vitest';
import { fetchSheet } from './api';

afterEach(() => vi.unstubAllGlobals());

// Live bug (2026-12-02): every song opened from search rendered as
// "Untitled / Unknown" with 0 chords, because /api/fetch-sheet wraps the
// analysis in {source_url, fetched_at, analysis} and we returned the wrapper.
test('fetchSheet returns the analysis, not the response wrapper', async () => {
  const analysis = { title: 'יום שישי חזר', artist: 'מתי כספי', sections: [{ name: 'פזמון', chords: [] }] };
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    source_url: 'https://www.tab4u.com/x', fetched_at: '2026-12-02', analysis,
  }))));
  expect(await fetchSheet('https://www.tab4u.com/x')).toEqual(analysis);
});
