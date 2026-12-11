import { afterEach, describe, expect, it, vi } from 'vitest';
import { createUnlockedAudioContext } from './playbackEngine';

class FakeCtx {
  state = 'suspended';
  resume = vi.fn(() => { this.state = 'running'; return Promise.resolve(); });
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete (navigator as unknown as { audioSession?: unknown }).audioSession;
});

describe('createUnlockedAudioContext', () => {
  it('asks iOS Safari to play through the silent switch and resumes a suspended context', () => {
    const session = { type: 'auto' };
    Object.defineProperty(navigator, 'audioSession', { value: session, configurable: true });
    vi.stubGlobal('AudioContext', FakeCtx);
    const ctx = createUnlockedAudioContext() as unknown as FakeCtx;
    expect(session.type).toBe('playback');
    expect(ctx.resume).toHaveBeenCalledOnce();
    expect(ctx.state).toBe('running');
  });

  it('falls back to webkitAudioContext and works without audioSession', () => {
    vi.stubGlobal('AudioContext', undefined);
    vi.stubGlobal('webkitAudioContext', FakeCtx);
    expect(createUnlockedAudioContext()).toBeInstanceOf(FakeCtx);
  });
});
