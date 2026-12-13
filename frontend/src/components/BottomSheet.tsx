import { useEffect, useRef, useState, type ReactNode } from 'react';
import { X } from 'lucide-react';

interface Props {
  label: string;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
}

/** How far (px) a downward drag must travel before letting go closes the sheet. */
const SWIPE_CLOSE_PX = 80;

/**
 * A phone bottom sheet that can always be closed: a close button that stays
 * in view while the sheet scrolls, a tap on the dimmed page above it,
 * a swipe down from its top, or Escape.
 */
export function BottomSheet({ label, closeLabel, onClose, children }: Props) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const [dragY, setDragY] = useState(0);
  const drag = useRef<{ startY: number; active: boolean } | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  function onTouchStart(e: React.TouchEvent) {
    // Only a drag that starts with the sheet scrolled to its top closes it;
    // otherwise the finger is scrolling the sheet's content.
    const atTop = (sheetRef.current?.scrollTop ?? 0) <= 0;
    drag.current = { startY: e.touches[0].clientY, active: atTop };
  }
  function onTouchMove(e: React.TouchEvent) {
    const d = drag.current;
    if (!d?.active) return;
    const dy = e.touches[0].clientY - d.startY;
    if (dy > 0 && (sheetRef.current?.scrollTop ?? 0) <= 0) setDragY(dy);
    else { setDragY(0); if (dy < 0) d.active = false; }
  }
  function onTouchEnd() {
    const closing = dragY > SWIPE_CLOSE_PX;
    drag.current = null;
    setDragY(0);
    if (closing) onClose();
  }

  return (
    <>
      <div
        data-testid="sheet-backdrop"
        aria-hidden
        className="fixed inset-0 z-40"
        style={{ background: 'rgba(18, 33, 39, 0.28)' }}
        onClick={onClose}
      />
      <div
        ref={sheetRef}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        className="pop sheet-in fixed inset-x-2 bottom-2 z-50 max-h-[72vh] overflow-y-auto overflow-x-hidden overscroll-contain"
        style={{
          maxWidth: 'calc(100vw - 1rem)',
          transform: dragY ? `translateY(${dragY}px)` : undefined,
          transition: dragY ? 'none' : 'transform 180ms var(--ease-out)',
        }}
        onTouchStart={onTouchStart}
        onTouchMove={onTouchMove}
        onTouchEnd={onTouchEnd}
        onTouchCancel={onTouchEnd}
      >
        {/* Grab handle and close button: pinned to the sheet's top while its content scrolls */}
        <div
          className="sticky top-0 z-10 flex items-center justify-center h-11"
          style={{ background: 'var(--color-surface)' }}
        >
          <span aria-hidden className="block h-1.5 w-10 rounded-full" style={{ background: 'var(--color-border-strong)' }} />
          <button
            type="button"
            className="ui-btn ui-btn-quiet ui-btn-square absolute top-1.5"
            style={{ insetInlineEnd: '0.5rem' }}
            onClick={onClose}
            aria-label={closeLabel}
          >
            <X size={18} aria-hidden />
          </button>
        </div>
        <div className="px-5 pb-5">{children}</div>
      </div>
    </>
  );
}
