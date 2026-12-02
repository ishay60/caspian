/**
 * The user's own pick of where a borrowed chord comes from.
 *
 * The analysis lists every parallel mode a borrowed chord fits, likeliest
 * first. The user can pick a different one; the pick applies to that chord
 * symbol in that key, in every song, and is kept in localStorage.
 */
import { useSyncExternalStore } from 'react';
import type { Interpretation, Key } from '../types';

const STORAGE_KEY = 'caspian-borrowed-choice';
const CHANGE_EVENT = 'caspian-borrowed-choice-change';

type Choices = Record<string, string>;

export function choiceKey(keyInfo: Pick<Key, 'root_name' | 'mode'>, symbol: string): string {
  return `${keyInfo.root_name}:${keyInfo.mode}:${symbol}`;
}

function load(): Choices {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : {};
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Choices;
  } catch { /* ignore */ }
  return {};
}

// Cached snapshot so useSyncExternalStore sees a stable value between changes.
let snapshot: Choices | null = null;
function getSnapshot(): Choices {
  if (snapshot === null) snapshot = load();
  return snapshot;
}

const EMPTY: Choices = {};
const getServerSnapshot = (): Choices => EMPTY;

function subscribe(onChange: () => void): () => void {
  const handler = () => { snapshot = null; onChange(); };
  window.addEventListener(CHANGE_EVENT, handler);
  window.addEventListener('storage', handler);
  return () => {
    window.removeEventListener(CHANGE_EVENT, handler);
    window.removeEventListener('storage', handler);
  };
}

/** Set (or, with null, clear) the user's pick for a chord in a key. */
export function setBorrowedChoice(key: string, detail: string | null): void {
  const next = { ...load() };
  if (detail === null) delete next[key];
  else next[key] = detail;
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* ignore */ }
  snapshot = null;
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

/** The user's pick (an interpretation's detail text) for this chord, if any. */
export function useBorrowedChoice(keyInfo: Pick<Key, 'root_name' | 'mode'> | null, symbol: string): string | null {
  const choices = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  if (!keyInfo) return null;
  return choices[choiceKey(keyInfo, symbol)] ?? null;
}

/**
 * Put the picked borrowed source first among the borrowed interpretations,
 * keeping everything else in the analysis order. A pick that no longer
 * matches any interpretation is ignored.
 */
export function orderByChoice(
  interps: Interpretation[],
  choice: string | null,
): Interpretation[] {
  if (!choice) return interps;
  const picked = interps.find(i => i.type === 'borrowed' && i.detail === choice);
  if (!picked) return interps;
  const firstBorrowed = interps.findIndex(i => i.type === 'borrowed');
  const rest = interps.filter(i => i !== picked);
  rest.splice(firstBorrowed, 0, picked);
  return rest;
}
