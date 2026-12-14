import type { AnalysisResult, ChordSubstitution, DetectFormatResponse, LlmAnalysisResult, Section, SearchResult } from './types';

export async function analyzeChords(text: string): Promise<AnalysisResult> {
  const resp = await fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(typeof body?.detail === 'string' ? body.detail : "Couldn't analyse this song. Try again in a moment.");
  }
  return resp.json();
}

export async function analyzeSectionChords(
  sectionName: string,
  chordSymbols: string[],
  keyRootName: string,
  keyMode: string,
): Promise<Section> {
  const resp = await fetch('/api/analyze-section', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      section_name: sectionName,
      chord_symbols: chordSymbols,
      key_root_name: keyRootName,
      key_mode: keyMode,
    }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Analysis failed' }));
    throw new Error(body.detail ?? 'Analysis failed');
  }
  return resp.json();
}

export async function getChordCompletions(
  prefix: string,
  keyRootName: string,
  keyMode: string,
  prevChord?: string,
  nextChord?: string,
  limit = 30,
): Promise<string[]> {
  const params = new URLSearchParams({
    prefix,
    key_root_name: keyRootName,
    key_mode: keyMode,
    limit: String(limit),
  });
  if (prevChord != null && prevChord !== '') params.set('prev_chord', prevChord);
  if (nextChord != null && nextChord !== '') params.set('next_chord', nextChord);
  const resp = await fetch(`/api/chord-completions?${params.toString()}`);
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Chord completion failed' }));
    throw new Error(body.detail ?? 'Chord completion failed');
  }
  const data = await resp.json();
  return data.completions ?? [];
}

export interface LlmStatus {
  free_available: boolean;
  free_per_day: number;
}

/** A narrative failure the server names by code, for the page to word. */
export class LlmError extends Error {
  code: string;
  /** Seconds until the free model takes requests again, when the server knows. */
  retryIn: number | null;
  constructor(code: string, retryIn: number | null = null) {
    super(code);
    this.code = code;
    this.retryIn = retryIn;
  }
}

/** Whether the server can write narratives on its free models, without the visitor's key. */
export async function getLlmStatus(): Promise<LlmStatus> {
  const resp = await fetch('/api/llm-status');
  if (!resp.ok) return { free_available: false, free_per_day: 0 };
  return resp.json();
}

export async function requestLlmAnalysis(
  analysisResult: AnalysisResult,
  options?: { anthropicApiKey?: string; openaiApiKey?: string },
): Promise<LlmAnalysisResult> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (options?.anthropicApiKey) headers['X-Anthropic-Api-Key'] = options.anthropicApiKey;
  else if (options?.openaiApiKey) headers['X-OpenAI-Api-Key'] = options.openaiApiKey;

  const resp = await fetch('/api/llm-analyze', {
    method: 'POST',
    headers,
    body: JSON.stringify(analysisResult),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'LLM analysis failed' }));
    // {code: 'llm_busy' | 'llm_failed'}: the page words it in the visitor's language.
    if (body?.detail && typeof body.detail === 'object' && typeof body.detail.code === 'string') {
      const retryIn = typeof body.detail.retry_in === 'number' ? body.detail.retry_in : null;
      throw new LlmError(body.detail.code, retryIn);
    }
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'LLM analysis failed');
  }
  return resp.json();
}

export interface SearchSongsResponse {
  query: string;
  source: string;
  results: SearchResult[];
  total: number;
  /** Sites that didn't answer this search (the results come from the cache and the other site). */
  unavailable?: string[];
}

export async function searchSongs(
  query: string,
  source: 'all' | 'ug' | 'tab4u' = 'all',
  limit: number = 10
): Promise<SearchSongsResponse> {
  const params = new URLSearchParams({
    q: query,
    source,
    limit: limit.toString()
  });

  const resp = await fetch(`/api/search-songs?${params}`);

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Search failed: ${msg}`);
  }

  return resp.json();
}

export async function fetchSheet(url: string): Promise<AnalysisResult> {
  const params = new URLSearchParams({ url });

  const resp = await fetch(`/api/fetch-sheet?${params}`);

  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(typeof body?.detail === 'string' ? body.detail : "Couldn't open this song. Try again in a moment.");
  }

  const body = await resp.json();
  // The sheet as paste-box text, so the user can correct it and keep their copy.
  return { ...body.analysis, sheet_text: body.input_text || undefined };
}

/** A song page sent from the user's browser with "Send to Caspian". */
export interface SentPage {
  source_url: string;
  site: string;
  /** Set when Caspian read the page itself (Ultimate Guitar, Tab4u). */
  analysis: AnalysisResult | null;
  /** The sheet as paste-box text (for any other site, the page's text to analyze). */
  input_text: string;
}

export async function fetchSent(key: string): Promise<SentPage> {
  const resp = await fetch(`/api/send/${encodeURIComponent(key)}`);
  if (!resp.ok) {
    const body = await resp.json().catch(() => null);
    throw new Error(typeof body?.detail === 'string' ? body.detail : "Couldn't open the page you sent. Send it again.");
  }
  const body = await resp.json();
  return {
    ...body,
    analysis: body.analysis ? { ...body.analysis, sheet_text: body.input_text || undefined } : null,
  };
}

export async function detectFormat(
  text: string,
  formatHint?: string
): Promise<DetectFormatResponse> {
  const resp = await fetch('/api/detect-format', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, format_hint: formatHint }),
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Format detection failed: ${msg}`);
  }

  return resp.json();
}

// ── Auth helpers ───────────────────────────────────────────────────

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const token = localStorage.getItem('caspian-auth-token');
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

// ── Song CRUD (cloud persistence) ──────────────────────────────────

export interface CloudSong {
  id: string;
  user_id: string;
  title: string;
  artist: string;
  key_root: string;
  key_mode: string;
  input_text: string;
  created_at: string;
  updated_at: string;
  last_opened_at: string;
  metadata: Record<string, unknown>;
  analysis_metadata: Record<string, unknown> | null;
}

export interface SaveSongPayload {
  title: string;
  artist: string;
  key_root: string;
  key_mode: string;
  input_text: string;
  metadata?: Record<string, unknown>;
  analysis_metadata?: Record<string, unknown> | null;
}

export async function listCloudSongs(
  query?: string,
  limit?: number,
): Promise<CloudSong[]> {
  const params = new URLSearchParams();
  if (query != null && query !== '') params.set('q', query);
  if (limit != null) params.set('limit', String(limit));

  const qs = params.toString();
  const resp = await fetch(`/api/songs${qs ? `?${qs}` : ''}`, {
    headers: { ...authHeaders() },
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to list songs: ${msg}`);
  }

  return resp.json();
}

export async function createCloudSong(
  payload: SaveSongPayload,
): Promise<CloudSong> {
  const resp = await fetch('/api/songs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(payload),
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to create song: ${msg}`);
  }

  return resp.json();
}

export async function getCloudSong(songId: string): Promise<CloudSong> {
  const resp = await fetch(`/api/songs/${encodeURIComponent(songId)}`, {
    headers: { ...authHeaders() },
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to get song: ${msg}`);
  }

  return resp.json();
}

export async function updateCloudSong(
  songId: string,
  payload: SaveSongPayload,
): Promise<CloudSong> {
  const resp = await fetch(`/api/songs/${encodeURIComponent(songId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(payload),
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to update song: ${msg}`);
  }

  return resp.json();
}

export async function touchCloudSong(songId: string): Promise<void> {
  const resp = await fetch(`/api/songs/${encodeURIComponent(songId)}/touch`, {
    method: 'POST',
    headers: { ...authHeaders() },
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to touch song: ${msg}`);
  }
}

export async function deleteCloudSong(songId: string): Promise<void> {
  const resp = await fetch(`/api/songs/${encodeURIComponent(songId)}`, {
    method: 'DELETE',
    headers: { ...authHeaders() },
  });

  if (!resp.ok) {
    const msg = await resp.text();
    throw new Error(`Failed to delete song: ${msg}`);
  }
}

// ── Auth API ───────────────────────────────────────────────────────

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  tier: 'free' | 'pro';
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: AuthUser;
}

export async function apiRegister(email: string, password: string, displayName: string): Promise<AuthResponse> {
  const resp = await fetch('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password, display_name: displayName }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Registration failed' }));
    throw new Error(body.detail ?? 'Registration failed');
  }
  return resp.json();
}

export async function apiLogin(email: string, password: string): Promise<AuthResponse> {
  const resp = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Login failed' }));
    throw new Error(body.detail ?? 'Login failed');
  }
  return resp.json();
}

export async function apiGetMe(token: string): Promise<AuthUser> {
  const resp = await fetch('/api/auth/me', {
    headers: { 'Authorization': `Bearer ${token}` },
  });
  if (!resp.ok) {
    throw new Error('Not authenticated');
  }
  return resp.json();
}

// ── Chord Substitutions ─────────────────────────────────────────────

export interface SubstitutionResponse {
  chord: string;
  substitutions: ChordSubstitution[];
}

export async function getChordSubstitutions(
  chord: string,
  keyRootName: string,
  keyMode: string,
  prevChord?: string,
  nextChord?: string,
  limit = 10,
): Promise<ChordSubstitution[]> {
  const params = new URLSearchParams({
    chord,
    key_root_name: keyRootName,
    key_mode: keyMode,
    limit: String(limit),
  });
  if (prevChord) params.set('prev_chord', prevChord);
  if (nextChord) params.set('next_chord', nextChord);

  const resp = await fetch(`/api/chord-substitutions?${params}`);
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Substitution failed' }));
    throw new Error(body.detail ?? 'Substitution failed');
  }
  const data: SubstitutionResponse = await resp.json();
  return data.substitutions;
}

// ── Sheet Scanning (OCR) ────────────────────────────────────────────

export interface ScanResult {
  scan_result: {
    title?: string;
    artist?: string;
    key?: string;
    time_signature?: string;
    sections?: Array<{
      name: string;
      bars: Array<{ chords: string[] }>;
    }>;
  };
  input_text: string;
}

export async function scanSheet(file: File, apiKey?: string): Promise<ScanResult> {
  const formData = new FormData();
  formData.append('file', file);

  const headers: Record<string, string> = {};
  const token = localStorage.getItem('caspian-auth-token');
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (apiKey) {
    headers['x-anthropic-api-key'] = apiKey;
  }

  const resp = await fetch('/api/scan-sheet', {
    method: 'POST',
    headers,
    body: formData,
  });

  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: 'Scan failed' }));
    throw new Error(body.detail ?? 'Scan failed');
  }

  return resp.json();
}

/** The visitor-facing words for a write-up error: a long wait (a used-up daily limit) says how long. */
export function llmErrorText(
  err: LlmError,
  t: { llmBusy: string; llmBusyLong: string; llmFailed: string },
): string {
  if (err.code !== 'llm_busy') return t.llmFailed;
  if (err.retryIn != null && err.retryIn > 90) {
    return t.llmBusyLong.replace('{n}', String(Math.ceil(err.retryIn / 60)));
  }
  return t.llmBusy;
}
