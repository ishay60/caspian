/**
 * Auto-scroll for reading a song while playing: scrolls the page down at a
 * steady speed until the end, like the Auto-scroll control on chord sites.
 *
 * Speeds are levels 1..10 in pixels per second. The range covers what
 * Chordie's seven levels measured in a browser (about 4 to 50 px/s).
 */

import { useCallback, useEffect, useRef, useState } from 'react';

export const SCROLL_SPEEDS = [4, 6, 9, 12, 15, 18, 23, 29, 37, 47] as const;
export const DEFAULT_SPEED = 6;
const SPEED_KEY = 'caspian-autoscroll-speed';

function storedSpeed(): number {
  try {
    const v = Number(localStorage.getItem(SPEED_KEY));
    return Number.isInteger(v) && v >= 1 && v <= SCROLL_SPEEDS.length ? v : DEFAULT_SPEED;
  } catch {
    return DEFAULT_SPEED;
  }
}

/** Keeps the screen on while scrolling, where the browser allows it. */
function useWakeLock(active: boolean) {
  useEffect(() => {
    if (!active || !('wakeLock' in navigator)) return;
    let lock: WakeLockSentinel | null = null;
    let cancelled = false;
    const request = () => {
      navigator.wakeLock.request('screen').then(l => {
        if (cancelled) l.release().catch(() => {});
        else lock = l;
      }).catch(() => {});
    };
    // The browser drops the lock when the tab is hidden; take it again on return.
    const onVisible = () => { if (document.visibilityState === 'visible') request(); };
    request();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener('visibilitychange', onVisible);
      lock?.release().catch(() => {});
    };
  }, [active]);
}

export function useAutoScroll() {
  const [running, setRunning] = useState(false);
  const [speed, setSpeedState] = useState(storedSpeed);
  const speedRef = useRef(speed);
  useEffect(() => { speedRef.current = speed; }, [speed]);

  const setSpeed = useCallback((next: number) => {
    const v = Math.min(SCROLL_SPEEDS.length, Math.max(1, Math.round(next)));
    setSpeedState(v);
    try { localStorage.setItem(SPEED_KEY, String(v)); } catch { /* private mode */ }
  }, []);

  useEffect(() => {
    if (!running) return;
    let frame = 0;
    let last: number | null = null;
    let carry = 0; // sub-pixel remainder: browsers round small scroll steps away
    let held = false; // a finger is on the screen: let the reader drag freely
    const hold = () => { held = true; };
    const release = () => { held = false; last = null; };

    const step = (now: number) => {
      if (last !== null && !held) {
        const dt = Math.min(now - last, 100) / 1000; // a stalled tab shouldn't jump
        carry += SCROLL_SPEEDS[speedRef.current - 1] * dt;
        const px = Math.floor(carry);
        if (px > 0) {
          carry -= px;
          window.scrollBy(0, px);
        }
        const end = document.documentElement.scrollHeight - window.innerHeight;
        if (window.scrollY >= end - 1) {
          setRunning(false);
          return;
        }
      }
      last = now;
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    window.addEventListener('touchstart', hold, { passive: true });
    window.addEventListener('touchend', release, { passive: true });
    window.addEventListener('touchcancel', release, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('touchstart', hold);
      window.removeEventListener('touchend', release);
      window.removeEventListener('touchcancel', release);
    };
  }, [running]);

  useWakeLock(running);

  const toggle = useCallback(() => setRunning(r => !r), []);
  const stop = useCallback(() => setRunning(false), []);
  return { running, toggle, stop, speed, setSpeed };
}

/** Text sizes for the play view, as a multiple of its normal size. */
export const TEXT_SCALES = [0.85, 1, 1.15, 1.3, 1.5, 1.75] as const;
const TEXT_KEY = 'caspian-play-text-size';

/** The play view's text size, remembered in this browser. */
export function usePlayTextScale() {
  const [i, setI] = useState(() => {
    try {
      const v = Number(localStorage.getItem(TEXT_KEY) ?? 1);
      return Number.isInteger(v) && v >= 0 && v < TEXT_SCALES.length ? v : 1;
    } catch {
      return 1;
    }
  });
  const set = useCallback((next: number) => {
    const v = Math.min(TEXT_SCALES.length - 1, Math.max(0, next));
    setI(v);
    try { localStorage.setItem(TEXT_KEY, String(v)); } catch { /* private mode */ }
  }, []);
  return { index: i, scale: TEXT_SCALES[i], setIndex: set };
}
