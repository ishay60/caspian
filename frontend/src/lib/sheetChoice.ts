/**
 * The user's own pick of which chord sheet to use for a song.
 *
 * Search shows the best-ranked version of each song, with the site's other
 * versions under it. When the user opens another version, or pastes a link
 * to one, that sheet becomes their pick for the song and comes up first in
 * later searches. Kept in localStorage, like the borrowed-chord picks.
 */
import type { SearchResult } from '../types';

const STORAGE_KEY = 'caspian-sheet-choice';

type Choices = Record<string, string>; // song key -> sheet URL

const norm = (s: string) => s.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

export function songKey(source: string, artist: string, title: string): string {
  return `${source}:${norm(artist)}:${norm(title)}`;
}

function load(): Choices {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : {};
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Choices;
  } catch { /* ignore */ }
  return {};
}

export function getSheetChoice(key: string): string | null {
  return load()[key] ?? null;
}

export function setSheetChoice(key: string, url: string): void {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...load(), [key]: url })); } catch { /* ignore */ }
}

/** The source a chord sheet link is from, or null if Caspian can't open it. */
export function sheetLinkSource(text: string): 'ultimate_guitar' | 'tab4u' | null {
  const t = text.trim();
  if (!/^https?:\/\/\S+$/i.test(t)) return null;
  let host: string;
  try { host = new URL(t).hostname.toLowerCase(); } catch { return null; }
  if (host === 'ultimate-guitar.com' || host.endsWith('.ultimate-guitar.com')) return 'ultimate_guitar';
  if (host === 'tab4u.com' || host.endsWith('.tab4u.com')) return 'tab4u';
  return null;
}

export interface ChosenResult extends SearchResult {
  /** True when this version is the one the user picked before. */
  picked?: boolean;
}

/**
 * Put the user's picked version on top of its song's entry: it takes the
 * ranked best's place, and the ranked best joins the other versions. A pick
 * that is no longer among the versions is ignored.
 */
export function applySheetChoice(result: SearchResult): ChosenResult {
  const url = getSheetChoice(songKey(result.source, result.artist, result.title));
  if (!url) return result;
  if (url === result.url) return { ...result, picked: true };
  const versions = result.versions ?? [];
  const chosen = versions.find(v => v.url === url);
  if (!chosen) return result;
  const { versions: _ignored, ...best } = result;
  void _ignored;
  // The pick stands in for its song's card: it keeps how well the song names the
  // query and the song's tab pages and Guitar Pro files, which are on the card only.
  return {
    ...chosen, picked: true, match: result.match, tabs: result.tabs, gp_files: result.gp_files,
    versions: [{ ...best, tabs: undefined, gp_files: undefined }, ...versions.filter(v => v !== chosen)],
  };
}
