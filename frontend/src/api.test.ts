import { afterEach, expect, test, vi } from 'vitest';
import { analyzeChords, fetchSheet } from './api';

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

// Live bug (2026-12-02): the user saw 'Fetch failed: {"detail":"Failed to fetch: HTTP 522"}'.
test('a failed fetch shows the server message as plain text', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    detail: "Ultimate Guitar isn't letting us open this song right now.",
  }), { status: 502 })));
  await expect(fetchSheet('https://tabs.ultimate-guitar.com/x')).rejects.toThrow(/^Ultimate Guitar isn't letting us/);
});

// Live bug (2026-12-02): pasting text with no chords showed a raw 'Internal Server Error'.
test('analyzeChords shows the server message, not JSON', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: "We couldn't find any chords in this text." }), { status: 400 })));
  await expect(analyzeChords('hello')).rejects.toThrow(/^We couldn't find any chords in this text\.$/);
});

// Roadmap card 'Let users correct a fetched sheet and save it' (2026-12-13).
test('fetchSheet keeps the sheet text for "Correct this sheet"', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    source_url: 'https://www.tab4u.com/x', fetched_at: '2026-12-13',
    analysis: { title: 'T', artist: 'A', sections: [] }, input_text: 'title: T\nartist: A\n\n[ ]\nAm\n',
  }))));
  expect((await fetchSheet('https://www.tab4u.com/x')).sheet_text).toBe('title: T\nartist: A\n\n[ ]\nAm\n');
});
