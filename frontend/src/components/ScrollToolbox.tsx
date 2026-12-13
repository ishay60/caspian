import { useEffect } from 'react';
import { Minus, Pause, Play, Plus } from 'lucide-react';
import { useSettings } from '../lib/settingsContext';
import { SCROLL_SPEEDS, TEXT_SCALES, useAutoScroll } from '../hooks/useAutoScroll';

/**
 * Floating playing tools for the play view: auto-scroll with its speed,
 * and the text size. Sits in the bottom corner so it stays in reach.
 */
export function ScrollToolbox({ textIndex, onTextIndex }: {
  textIndex: number;
  onTextIndex: (i: number) => void;
}) {
  const { t } = useSettings();
  const { running, toggle, stop, speed, setSpeed } = useAutoScroll();

  // Leaving the play view (the toolbox unmounts) stops the scroll in the hook.
  // Escape stops it too, for keyboards.
  useEffect(() => {
    if (!running) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') stop(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [running, stop]);

  const small = { minHeight: '2.25rem' };
  return (
    <div
      role="toolbar"
      aria-label={t.playingTools}
      // On a wide screen the chord inspector is pinned on the end side, and the bar
      // covered its bottom (Substitutions) where scrolling can't reach it; the
      // song column scrolls under the bar, so it sits on the start side there.
      className="pop fixed z-40 bottom-4 end-4 lg:end-auto lg:start-4 flex items-center gap-1 p-1.5"
      style={{ border: '1px solid var(--color-border)' }}
    >
      <button
        type="button"
        className={`ui-btn ${running ? 'ui-btn-primary' : 'ui-btn-quiet'}`}
        style={{ ...small, color: running ? undefined : 'var(--color-text)' }}
        aria-pressed={running}
        onClick={toggle}
        data-testid="autoscroll-toggle"
      >
        {running ? <Pause size={15} aria-hidden /> : <Play size={15} aria-hidden />}
        {running ? t.pauseScroll : t.autoScroll}
      </button>
      <div className="inline-flex items-center" role="group" aria-label={t.scrollSpeed}>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={small}
          onClick={() => setSpeed(speed - 1)}
          disabled={speed <= 1}
          aria-label={t.scrollSlower}
          title={t.scrollSlower}
        >
          <Minus size={15} aria-hidden />
        </button>
        <span
          className="tabular text-sm font-semibold text-center"
          style={{ minWidth: '1.75rem', color: 'var(--color-text)' }}
          aria-live="polite"
          title={t.scrollSpeed}
          data-testid="autoscroll-speed"
        >
          <span className="sr-only">{t.scrollSpeed} </span>{speed}
        </span>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={small}
          onClick={() => setSpeed(speed + 1)}
          disabled={speed >= SCROLL_SPEEDS.length}
          aria-label={t.scrollFaster}
          title={t.scrollFaster}
        >
          <Plus size={15} aria-hidden />
        </button>
      </div>
      <span aria-hidden className="mx-0.5 h-5 w-px" style={{ background: 'var(--color-border)' }} />
      <div className="inline-flex items-center" role="group" aria-label={t.textSize}>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={{ ...small, fontSize: '0.8rem', fontWeight: 600 }}
          onClick={() => onTextIndex(textIndex - 1)}
          disabled={textIndex <= 0}
          title={t.textSmaller}
        >
          <span aria-hidden>A−</span>
          <span className="sr-only">{t.textSmaller}</span>
        </button>
        <button
          type="button"
          className="ui-btn ui-btn-quiet ui-btn-square"
          style={{ ...small, fontSize: '1.05rem', fontWeight: 600 }}
          onClick={() => onTextIndex(textIndex + 1)}
          disabled={textIndex >= TEXT_SCALES.length - 1}
          title={t.textLarger}
        >
          <span aria-hidden>A+</span>
          <span className="sr-only">{t.textLarger}</span>
        </button>
      </div>
    </div>
  );
}
