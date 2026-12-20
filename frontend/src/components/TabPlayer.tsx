/**
 * Spike: the pasted tab rendered and played by alphaTab
 * (https://alphatab.net), with a sampled-instrument SoundFont.
 *
 * Loaded only when the player opens it, so the library (about 1.2 MB, 0.3 MB
 * gzipped), the notation font and the SoundFont (about 1 MB) are not part of
 * the main page. Text tabs have no rhythm: every bar shares its columns evenly
 * (see tabToAlphaTex), and the view says so. A Guitar Pro file (.gp3 to .gp)
 * carries its real rhythm, and alphaTab reads it as it is
 * (https://alphatab.net/docs/guides/supported-formats).
 */

import { useContext, useEffect, useMemo, useRef, useState } from 'react';
import { SongTitleContext } from '../lib/songTitle';
import { RecordingRhythmContext } from '../lib/recordingRhythm';
import type { AlphaTabApi } from '@coderline/alphatab';
import type { TabStaff } from '../types';
import { columnCount, tabToAlphaTex, tapRhythm } from '../lib/tabToAlphaTex';
import { useSettings } from '../lib/settingsContext';

const BASE = import.meta.env.BASE_URL;
const SPEEDS = [0.25, 0.5, 0.6, 0.75, 0.9, 1, 1.25];

/** Plays through the iPhone silent switch, as the chord player does (Safari 16.4+). */
/** One tab plays at a time: a player that starts tells the others on the page to pause. */
const PLAYING_EVENT = 'caspian-tab-playing';

function playLikeMusic() {
  const nav = navigator as Navigator & { audioSession?: { type: string } };
  if (nav.audioSession) nav.audioSession.type = 'playback';
}

/**
 * Keeps the played bar in view while the tab plays: when the cursor nears the
 * sticky header or the floating playing tools (or leaves the screen), the page
 * scrolls so the bar sits a quarter of the way down the free space.
 */
function freeSpace() {
  // The sticky header and the song map pinned under it.
  const top = Math.max(0, ...[...document.querySelectorAll('header, [data-pinned-top]')]
    .map(el => el.getBoundingClientRect().bottom));
  const tools = document.querySelector('[role="toolbar"]')?.getBoundingClientRect().top;
  return { top, bottom: Math.min(window.innerHeight, tools ?? window.innerHeight) };
}

function followCursor(host: HTMLElement | null) {
  const cursor = host?.querySelector('.at-cursor-bar');
  if (!cursor) return;
  const r = cursor.getBoundingClientRect();
  if (r.height === 0) return;
  const { top, bottom } = freeSpace();
  const margin = 12;
  if (r.top >= top + margin && r.bottom <= bottom - margin) return;
  window.scrollBy({ top: r.top - top - Math.max(bottom - top - r.height, 0) / 4, behavior: 'smooth' });
}

/** Once the score is drawn: scroll just enough that it isn't hidden under the playing tools. */
function revealScore(el: HTMLElement | null) {
  if (!el) return;
  const r = el.getBoundingClientRect();
  const { top, bottom } = freeSpace();
  const margin = 12;
  if (r.bottom <= bottom - margin) return;
  // Never past the player's own top, so its Play button stays in sight.
  const player = el.closest('[data-testid="tab-player"]') ?? el;
  const by = Math.min(r.bottom - bottom + margin, player.getBoundingClientRect().top - top - margin);
  if (by > 0) window.scrollBy({ top: by, behavior: 'smooth' });
}

export default function TabPlayer({ tabs: tabsProp, file, bpm = 90 }: {
  tabs?: TabStaff[];
  /** A Guitar Pro file's bytes: played as written, with its real rhythm. */
  file?: Uint8Array;
  bpm?: number;
}) {
  const { t } = useSettings();
  // Sections hand over a freshly filtered list on every render. Keep the same staves the same
  // list, or every redraw of the song (a scroll, a chord picked) tore the player down mid-play,
  // and with two tab parts on a sheet Play stopped doing anything (2026-12-20).
  const tabsKey = tabsProp ? JSON.stringify(tabsProp) : '';
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const tabs = useMemo(() => tabsProp, [tabsKey]);
  const host = useRef<HTMLDivElement>(null);
  const api = useRef<AlphaTabApi | null>(null);
  const [ready, setReady] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [loop, setLoop] = useState(false);
  // Count-in and click: alphaTab's countInVolume / metronomeVolume (0 = off).
  // https://alphatab.net/docs/reference/api/countinvolume
  // https://alphatab.net/docs/reference/api/metronomevolume
  const [countIn, setCountIn] = useState(true);
  const [metronome, setMetronome] = useState(false);
  const [scoreBpm, setScoreBpm] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  // Tap-along: one tap per column gives a pasted tab the rhythm you tap.
  const [tapping, setTapping] = useState<number[] | null>(null);
  const [tapped, setTapped] = useState<{ lengths: number[]; bpm: number } | null>(null);
  // Rhythm from a near-identical Guitar Pro transcription, when the server has that switched on.
  const title = useContext(SongTitleContext);
  const [archive, setArchive] = useState<{ lengths: number[]; bpm: number; aligned: number } | null>(null);
  useEffect(() => {
    setArchive(null);
    if (!tabs || !title) return;
    let gone = false;
    fetch('/api/archive-rhythm', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, staves: tabs }),
    }).then(r => (r.ok ? r.json() : null)).then(j => { if (!gone && j?.rhythm) setArchive(j.rhythm); }).catch(() => {});
    return () => { gone = true; };
  }, [tabs, title]);
  const needed = tabs ? columnCount(tabs) : 0;
  // A tab written from a recording keeps the timing heard in it, while the tab is the one written.
  const heard = useContext(RecordingRhythmContext);
  const recorded = heard && heard.starts.length === needed ? heard : null;
  const rhythm = tapped ?? archive;
  const tap = () => {
    if (!tapping) return;
    const next = [...tapping, performance.now()];
    if (next.length < needed) { setTapping(next); return; }
    setTapping(null);
    setTapped(tapRhythm(next));
  };
  useEffect(() => {
    if (!tapping) return;
    const onKey = (e: KeyboardEvent) => { if (e.code === 'Space' && !e.repeat) { e.preventDefault(); tap(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });
  // The player is rebuilt when the tab changes: keep the chosen settings.
  const countInRef = useRef(countIn); countInRef.current = countIn;
  const metronomeRef = useRef(metronome); metronomeRef.current = metronome;
  const speedRef = useRef(speed); speedRef.current = speed;
  const loopRef = useRef(loop); loopRef.current = loop;
  const [tracks, setTracks] = useState<string[]>([]);
  const [track, setTrack] = useState(0);

  useEffect(() => {
    let cancelled = false;
    import('@coderline/alphatab').then(at => {
      if (cancelled || !host.current) return;
      const a = new at.AlphaTabApi(host.current, {
        core: { fontDirectory: `${BASE}font/` },
        display: { staveProfile: at.StaveProfile.Tab, layoutMode: at.LayoutMode.Page, scale: 0.9 },
        player: {
          playerMode: at.PlayerMode.EnabledSynthesizer,
          soundFont: `${BASE}soundfont/sonivox.sf3`,
          // alphaTab's own scrolling moves the page to the bar's place inside the
          // score, not on the page, so on a phone it jumped to the top of the song
          // (2026-12-13). The player follows the cursor itself (followCursor).
          scrollMode: at.ScrollMode.Off,
          enableCursor: true,
        },
      });
      a.playerReady.on(() => setReady(true));
      a.countInVolume = countInRef.current ? 1 : 0;
      a.metronomeVolume = metronomeRef.current ? 1 : 0;
      a.playbackSpeed = speedRef.current;
      a.isLooping = loopRef.current;
      a.playerStateChanged.on(e => {
        const now = e.state === at.synth.PlayerState.Playing;
        setPlaying(now);
        if (now) document.dispatchEvent(new CustomEvent(PLAYING_EVENT, { detail: a }));
      });
      let revealed = false;
      a.renderFinished.on(() => {
        if (revealed) return;
        revealed = true;
        requestAnimationFrame(() => revealScore(host.current));
      });
      a.playedBeatChanged.on(() => requestAnimationFrame(() => followCursor(host.current)));
      a.error.on(() => setFailed(true));
      a.scoreLoaded.on(score => {
        setTracks(score.tracks.map((tr, i) => tr.name || `${i + 1}`)); setTrack(0);
        setScoreBpm(score.tempo || null);
      });
      if (file) a.load(file);
      else if (rhythm) a.tex(tabToAlphaTex(tabs ?? [], rhythm.bpm, rhythm.lengths));
      else if (recorded) a.tex(tabToAlphaTex(tabs ?? [], recorded.bpm, { starts: recorded.starts }));
      else a.tex(tabToAlphaTex(tabs ?? [], bpm));
      api.current = a;
    }).catch(() => setFailed(true));
    return () => {
      cancelled = true;
      api.current?.destroy();
      api.current = null;
    };
  }, [tabs, file, bpm, rhythm, recorded]);

  useEffect(() => {
    const onOther = (e: Event) => {
      const a = api.current;
      if (a && (e as CustomEvent).detail !== a) a.pause();
    };
    document.addEventListener(PLAYING_EVENT, onOther);
    return () => document.removeEventListener(PLAYING_EVENT, onOther);
  }, []);

  const button = 'px-2 py-1 text-xs rounded-[var(--radius-md)] border';
  return (
    <div data-testid="tab-player">
      <div className="flex flex-wrap items-center gap-2 mb-2" dir="ltr">
        <button
          type="button" className={button} disabled={!ready}
          onClick={() => { playLikeMusic(); api.current?.playPause(); }}
          data-testid="tab-play"
        >{playing ? t.tabPause : t.tabPlay}</button>
        <label className="text-xs flex items-center gap-1">
          {t.tabSpeed}
          <select
            value={speed}
            onChange={e => { const v = Number(e.target.value); setSpeed(v); if (api.current) api.current.playbackSpeed = v; }}
          >{SPEEDS.map(s => <option key={s} value={s}>{Math.round(s * 100)}%</option>)}</select>
          {scoreBpm ? <span className="tabular" data-testid="tab-bpm" style={{ color: 'var(--color-neutral)' }}>= {Math.round(scoreBpm * speed)} BPM</span> : null}
        </label>
        <label className="text-xs flex items-center gap-1">
          <input
            type="checkbox" checked={countIn} data-testid="tab-count-in"
            onChange={e => { setCountIn(e.target.checked); if (api.current) api.current.countInVolume = e.target.checked ? 1 : 0; }}
          />
          {t.tabCountIn}
        </label>
        <label className="text-xs flex items-center gap-1">
          <input
            type="checkbox" checked={metronome} data-testid="tab-metronome"
            onChange={e => { setMetronome(e.target.checked); if (api.current) api.current.metronomeVolume = e.target.checked ? 1 : 0; }}
          />
          {t.tabMetronome}
        </label>
        <label className="text-xs flex items-center gap-1">
          <input
            type="checkbox" checked={loop}
            onChange={e => { setLoop(e.target.checked); if (api.current) api.current.isLooping = e.target.checked; }}
          />
          {t.tabLoop}
        </label>
        {tracks.length > 1 && (
          <label className="text-xs flex items-center gap-1">
            {t.gpTrack}
            <select
              value={track} data-testid="tab-track"
              onChange={e => {
                const i = Number(e.target.value); setTrack(i);
                const score = api.current?.score;
                if (score) api.current?.renderTracks([score.tracks[i]]);
              }}
            >{tracks.map((name, i) => <option key={i} value={i}>{name}</option>)}</select>
          </label>
        )}
        {tabs && needed > 1 && !tapping && (
          <button type="button" className={button} onClick={() => { api.current?.stop(); setTapping([]); }} data-testid="tab-tap-start">
            {tapped ? t.tapAgain : t.tapStart}
          </button>
        )}
        {tapped && !tapping && (
          <button type="button" className="text-xs underline" onClick={() => setTapped(null)}>{t.tapClear}</button>
        )}
        {!ready && !failed && <span className="text-xs" style={{ color: 'var(--color-neutral)' }}>{t.tabLoading}</span>}
        {failed && <span className="text-xs" style={{ color: 'var(--color-error, #b00)' }}>{t.tabLoadFailed}</span>}
      </div>
      {tapping ? (
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <button
            type="button" className="ui-btn" data-testid="tab-tap"
            onPointerDown={e => { e.preventDefault(); tap(); }}
          >{t.tapButton} ({tapping.length}/{needed})</button>
          <span dir="auto" className="text-xs" style={{ color: 'var(--color-neutral)' }}>{t.tapHelp}</span>
          <button type="button" className="text-xs underline" onClick={() => setTapping(null)}>{t.tapCancel}</button>
        </div>
      ) : (
        <p dir="auto" className="text-xs mb-2" style={{ color: 'var(--color-neutral)' }}>
          {file ? t.gpRealRhythm : tapped ? t.tapYours : archive ? t.archiveRhythm.replace('{pct}', String(Math.round(archive.aligned * 100))) : recorded ? t.recordingRhythm.replace('{bpm}', String(Math.round(recorded.bpm))) : t.tabPracticeTiming}
        </p>
      )}
      <div ref={host} className="tab-player-score" style={{ background: '#fff', color: '#000', borderRadius: 'var(--radius-md)' }} />
    </div>
  );
}
