/**
 * Put an edited tab staff back into the text it came from.
 *
 * The staff is found by its lines as the analysis returned them (the staff
 * as written). Lines are compared without trailing spaces, and if that
 * finds nothing, without leading spaces too, since a paste can indent its
 * tab. Returns null when the staff isn't in the text.
 */
export function replaceStaff(source: string, staffLines: string[], edited: string): string | null {
  const want = staffLines.filter((l, i) => l.trim() || i < staffLines.length - 1);
  if (want.length === 0) return null;
  const nl = source.includes('\r\n') ? '\r\n' : '\n';
  const lines = source.split(/\r?\n/);
  for (const norm of [(s: string) => s.trimEnd(), (s: string) => s.trim()]) {
    const target = want.map(norm);
    for (let i = 0; i + target.length <= lines.length; i++) {
      if (target.every((t, k) => norm(lines[i + k]) === t)) {
        const replacement = edited.replace(/\r\n/g, '\n').replace(/\n+$/, '').split('\n');
        return [...lines.slice(0, i), ...replacement, ...lines.slice(i + target.length)].join(nl);
      }
    }
  }
  return null;
}
