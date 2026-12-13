import { describe, it, expect } from 'vitest';
import { LlmError, llmErrorText } from './api';

const t = { llmBusy: 'busy', llmBusyLong: 'wait {n} min', llmFailed: 'failed' };

describe('llmErrorText', () => {
  it('says how long when the daily limit ran out', () => {
    expect(llmErrorText(new LlmError('llm_busy', 432.5), t)).toBe('wait 8 min');
  });
  it('keeps "a minute" for a short wait or none', () => {
    expect(llmErrorText(new LlmError('llm_busy', 40), t)).toBe('busy');
    expect(llmErrorText(new LlmError('llm_busy'), t)).toBe('busy');
  });
  it('words other failures as failed', () => {
    expect(llmErrorText(new LlmError('llm_failed', 500), t)).toBe('failed');
  });
});
