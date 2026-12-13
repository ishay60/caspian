/** A section's heading. Names Caspian made up itself ("section_2", "default")
 *  are shown as "Part 2" / "חלק 2", or not at all for a song of one part. */
export function sectionHeading(name: string, partWord: string): string {
  const m = /^section_(\d+)$/.exec(name.trim());
  if (m) return `${partWord} ${m[1]}`;
  if (name.trim() === 'default') return '';
  return name;
}
