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
          scrollMode: at.ScrollMode.OffScreen,
          enableCursor: true,
        },
      });
      a.playerReady.on(() => setReady(true));
      a.playerStateChanged.on(e => setPlaying(e.state === at.synth.PlayerState.Playing));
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
