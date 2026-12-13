import { describe, it, expect } from 'vitest';
import { sectionHeading, sectionHeadings } from './sectionName';

const he = { part: 'חלק', tabNotes: 'טאב' };
const en = { part: 'Part', tabNotes: 'Tab' };

describe('sectionHeading', () => {
  it('names made-up parts in the UI language', () => {
    expect(sectionHeading('section_2', he)).toBe('חלק 2');
    expect(sectionHeading('section_2', en)).toBe('Part 2');
  });
  it('hides the single default part', () => {
    expect(sectionHeading('default', he)).toBe('');
  });
  it('translates the Tab heading of a tab page', () => {
    expect(sectionHeading('Tab', he)).toBe('טאב');
    expect(sectionHeading('Tab', en)).toBe('Tab');
  });
  it('keeps names that came from the sheet', () => {
    expect(sectionHeading('Chorus', he)).toBe('Chorus');
  });
});

describe('sectionHeadings', () => {
  it('numbers untitled sections among themselves', () => {
    expect(sectionHeadings(['', 'Chorus', '', 'section_7', ''], en))
      .toEqual(['Part 1', 'Chorus', 'Part 2', 'Part 7', 'Part 3']);
  });
});
