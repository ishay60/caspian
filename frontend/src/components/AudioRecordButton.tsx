/** Record a short clip from the microphone and read its notes (Notes from a recording). */

import { Mic, Square } from 'lucide-react';
import { useWords } from '../lib/settingsContext';
import { MAX_RECORD_SECONDS, useMicRecorder } from '../lib/useMicRecorder';

export function AudioRecordButton({ onClip, disabled }: { onClip: (clip: Blob) => void; disabled?: boolean }) {
  const t = useWords();
  const rec = useMicRecorder(onClip);
  const busy = rec.state !== 'idle';
  const label = rec.state === 'recording'
    ? t.recStop.replace('{s}', String(rec.seconds)).replace('{max}', String(MAX_RECORD_SECONDS))
    : rec.state === 'asking' ? t.recAsking : t.recStart;
  const error = rec.error === 'blocked' ? t.recBlocked : rec.error === 'unsupported' ? t.recUnsupported
    : rec.error === 'failed' ? t.recFailed : null;
  return (
    <>
      <button
        type="button" className="ui-btn ui-btn-quiet" data-testid="audio-record"
        aria-pressed={busy} disabled={disabled && !busy}
        onClick={() => (busy ? rec.stop() : rec.start())}
      >
        {busy ? <Square size={13} aria-hidden /> : <Mic size={15} aria-hidden />}
        {label}
      </button>
      {rec.state === 'recording' && (
        <span className="sr-only" role="status">{t.recOn}</span>
      )}
      {error && (
        <p className="basis-full text-sm" dir="auto" role="alert" data-testid="audio-record-error" style={{ color: 'var(--color-text-secondary)' }}>
          {error}
        </p>
      )}
    </>
  );
}
