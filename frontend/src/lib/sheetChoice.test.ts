import { beforeEach, describe, expect, it } from 'vitest';
import { applySheetChoice, setSheetChoice, songKey } from './sheetChoice';
import type { SearchResult } from '../types';

const base = { artist: 'Lynyrd Skynyrd', title: 'Free Bird', source: 'ultimate_guitar' as const, rating: 4, rating_count: 10 };
const v1: SearchResult = { ...base, url: 'u/ver1', version: 1, kind: 'chords', match: 0 };
const v2: SearchResult = { ...base, url: 'u/ver2', version: 2, kind: 'chords', match: 0 };
const tab: SearchResult = { ...base, url: 'u/solo', kind: 'tab', part: 'solo' };
const gp: SearchResult = { ...base, url: 'u/gp', kind: 'gp' };
const card: SearchResult = { ...base, url: 'u/ver3', version: 3, kind: 'chords', match: 2, versions: [v1, v2], tabs: [tab], gp_files: [gp] };

describe('applySheetChoice', () => {
  beforeEach(() => localStorage.clear());

  it('keeps the card as is without a pick', () => {
    expect(applySheetChoice(card)).toBe(card);
  });

  it('a picked version keeps the song\'s match and tab pages', () => {
    setSheetChoice(songKey('ultimate_guitar', 'Lynyrd Skynyrd', 'Free Bird'), 'u/ver2');
    const r = applySheetChoice(card);
    expect(r.url).toBe('u/ver2');
    expect(r.picked).toBe(true);
    expect(r.match).toBe(2);
    expect(r.tabs).toEqual([tab]);
    expect(r.gp_files).toEqual([gp]);
    expect(r.versions?.map(v => v.url)).toEqual(['u/ver3', 'u/ver1']);
    expect(r.versions?.[0].tabs).toBeUndefined();
    expect(r.versions?.[0].gp_files).toBeUndefined();
  });
});
