import { describe, it, expect } from 'vitest';
import { replaceStaff } from './tabEdit';

const SHEET = [
  'Intro', '',
  'e|-----0-----|', 'B|---1---1---|', 'G|-2-------2-|', 'D|-----------|', 'A|-3---------|', 'E|-----------|',
  '', 'C   G   Am  F', 'words go here',
].join('\n');

describe('replaceStaff', () => {
  const staff = SHEET.split('\n').slice(2, 8);

  it('puts the edited staff where the old one was', () => {
    const edited = staff.map(l => l.replace('-3-', '-2-')).join('\n');
    const out = replaceStaff(SHEET, staff, edited)!;
    expect(out.split('\n')[6]).toBe('A|-2---------|');
    expect(out.split('\n').slice(0, 2)).toEqual(['Intro', '']);
    expect(out.split('\n').slice(-2)).toEqual(['C   G   Am  F', 'words go here']);
  });

  it('finds a staff the paste indented or padded', () => {
    const padded = SHEET.split('\n').map((l, i) => (i >= 2 && i < 8 ? `  ${l}   ` : l)).join('\n');
    expect(replaceStaff(padded, staff, 'e|--|')).toContain('e|--|');
  });

  it('keeps Windows line ends', () => {
    expect(replaceStaff(SHEET.replace(/\n/g, '\r\n'), staff, 'e|--|')).toContain('Intro\r\n');
  });

  it('says so when the staff is not in the text', () => {
    expect(replaceStaff(SHEET, ['x|---|'], 'e|--|')).toBeNull();
  });

  it('a staff can grow a line or lose one', () => {
    const out = replaceStaff(SHEET, staff, staff.slice(0, 4).join('\n'))!;
    expect(out.split('\n')).toHaveLength(SHEET.split('\n').length - 2);
  });
});
