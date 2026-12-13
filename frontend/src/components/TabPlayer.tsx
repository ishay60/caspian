/**
 * Spike: the pasted tab rendered and played by alphaTab
 * (https://alphatab.net), with a sampled-instrument SoundFont.
 *
 * Loaded only when the player opens it, so the library (about 1.2 MB, 0.3 MB
 * gzipped), the notation font and the SoundFont (about 1 MB) are not part of
 * the main page. Text tabs have no rhythm: every bar shares its columns evenly
 * (see tabToAlphaTex), and the view says so.
 */

import { useEffect, useRef, useState } from 'react';
import type { AlphaTabApi } from '@coderline/alphatab';
import type { TabStaff } from '../types';
import { tabToAlphaTex } from '../lib/tabToAlphaTex';
import { useSettings } from '../lib/settingsContext';

const BASE = import.meta.env.BASE_URL;
const SPEEDS = [0.5, 0.75, 1];

/** Plays through the iPhone silent switch, as the chord player does (Safari 16.4+). */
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

export default function TabPlayer({ tabs, bpm = 90 }: { tabs: TabStaff[]; bpm?: number }) {
  const { t } = useSettings();
  const host = useRef<HTMLDivElement>(null);
  const api = useRef<AlphaTabApi | null>(null);
  const [ready, setReady] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [loop, setLoop] = useState(false);
  const [failed, setFailed] = useState(false);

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
      a.playerStateChanged.on(e => setPlaying(e.state === at.synth.PlayerState.Playing));
      let revealed = false;
      a.renderFinished.on(() => {
        if (revealed) return;
        revealed = true;
        requestAnimationFrame(() => revealScore(host.current));
      });
      a.playedBeatChanged.on(() => requestAnimationFrame(() => followCursor(host.current)));
      a.error.on(() => setFailed(true));
      a.tex(tabToAlphaTex(tabs, bpm));
      api.current = a;
    }).catch(() => setFailed(true));
    return () => {
      cancelled = true;
      api.current?.destroy();
      api.current = null;
    };
  }, [tabs, bpm]);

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
        </label>
        <label className="text-xs flex items-center gap-1">
          <input
            type="checkbox" checked={loop}
            onChange={e => { setLoop(e.target.checked); if (api.current) api.current.isLooping = e.target.checked; }}
          />
          {t.tabLoop}
        </label>
        {!ready && !failed && <span className="text-xs" style={{ color: 'var(--color-neutral)' }}>{t.tabLoading}</span>}
        {failed && <span className="text-xs" style={{ color: 'var(--color-error, #b00)' }}>{t.tabLoadFailed}</span>}
      </div>
      <p dir="auto" className="text-xs mb-2" style={{ color: 'var(--color-neutral)' }}>{t.tabPracticeTiming}</p>
      <div ref={host} className="tab-player-score" style={{ background: '#fff', color: '#000', borderRadius: 'var(--radius-md)' }} />
    </div>
  );
}
