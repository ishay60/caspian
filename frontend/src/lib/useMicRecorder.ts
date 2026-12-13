/**
 * Record a short clip from the microphone, in the browser only.
 *
 * Uses MediaRecorder (Safari 14.1+/iOS 14.5+, Chrome, Firefox:
 * https://caniuse.com/mediarecorder). The format is whatever the browser
 * records (WebM/Opus in Chrome and Firefox, MP4/AAC in Safari:
 * https://webkit.org/blog/11353/mediarecorder-api/); the Blob carries
 * recorder.mimeType so decodeAudioData can read it. Nothing is uploaded.
 *
 * The microphone is released (every track stopped) whenever recording ends:
 * Stop, the time limit, an error, a Stop pressed while the browser is still
 * asking for permission, and the component going away.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

export const MAX_RECORD_SECONDS = 30;

/** Containers tried in order; the first the browser can record is used. */
const TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];

export type MicError = 'blocked' | 'failed' | 'unsupported';

export interface MicRecorderApi {
  /** 'asking': waiting for the browser's microphone permission. */
  state: 'idle' | 'asking' | 'recording';
  /** Whole seconds recorded so far. */
  seconds: number;
  error: MicError | null;
  start: () => void;
  stop: () => void;
}

function pickType(): string | undefined {
  const isSupported = typeof MediaRecorder.isTypeSupported === 'function'
    ? (t: string) => MediaRecorder.isTypeSupported(t) : () => false;
  return TYPES.find(isSupported);
}

export function useMicRecorder(onDone: (clip: Blob) => void, maxSeconds = MAX_RECORD_SECONDS): MicRecorderApi {
  const [state, setState] = useState<MicRecorderApi['state']>('idle');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<MicError | null>(null);
  const sessionRef = useRef(0);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const timersRef = useRef<number[]>([]);
  const onDoneRef = useRef(onDone);
  useEffect(() => { onDoneRef.current = onDone; }, [onDone]);

  const release = useCallback(() => {
    timersRef.current.forEach(id => { clearInterval(id); clearTimeout(id); });
    timersRef.current = [];
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
  }, []);

  const start = useCallback(async () => {
    if (streamRef.current || recorderRef.current) return;
    const session = ++sessionRef.current;
    setError(null);
    setSeconds(0);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('unsupported');
      return;
    }
    setState('asking');
    let stream: MediaStream;
    try {
      // Music, not a call: no echo cancelling, noise suppression or level riding.
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
    } catch (e) {
      if (session !== sessionRef.current) return;
      setState('idle');
      setError(e instanceof DOMException && e.name === 'NotAllowedError' ? 'blocked' : 'failed');
      return;
    }
    if (session !== sessionRef.current) {
      // Stop was pressed (or the page closed) while the browser was asking.
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    streamRef.current = stream;
    let recorder: MediaRecorder;
    try {
      const type = pickType();
      recorder = type ? new MediaRecorder(stream, { mimeType: type }) : new MediaRecorder(stream);
    } catch {
      release();
      setState('idle');
      setError('failed');
      return;
    }
    const chunks: Blob[] = [];
    recorder.ondataavailable = e => { if (e.data.size > 0) chunks.push(e.data); };
    recorder.onstop = () => {
      release();
      recorderRef.current = null;
      if (session !== sessionRef.current) return; // dropped (page closed)
      setState('idle');
      const clip = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type || 'audio/webm' });
      if (clip.size > 0) onDoneRef.current(clip);
    };
    recorder.onerror = () => {
      if (recorder.state !== 'inactive') recorder.stop();
      else release();
      setError('failed');
    };
    recorderRef.current = recorder;
    recorder.start();
    setState('recording');
    const began = Date.now();
    timersRef.current.push(
      window.setInterval(() => setSeconds(Math.min(maxSeconds, Math.floor((Date.now() - began) / 1000))), 250),
      window.setTimeout(() => { if (recorder.state !== 'inactive') recorder.stop(); }, maxSeconds * 1000),
    );
  }, [maxSeconds, release]);

  const stop = useCallback(() => {
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== 'inactive') {
      recorder.stop(); // onstop releases the mic and hands over the clip
      return;
    }
    sessionRef.current++; // a permission prompt still open: its answer is dropped
    release();
    setState('idle');
  }, [release]);

  // Leaving the page section: drop the clip and release the mic.
  useEffect(() => () => {
    sessionRef.current++;
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== 'inactive') recorder.stop();
    release();
  }, [release]);

  return { state, seconds, error, start: () => void start(), stop };
}
