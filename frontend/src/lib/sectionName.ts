/** A section's heading. Names Caspian made up itself ("section_2", "default",
 *  "Tab") are shown in the UI's language: "Part 2" / "חלק 2", "Tab" / "טאב",
 *  or not at all for a song of one part. */
export function sectionHeading(name: string, words: { part: string; tabNotes: string }): string {
  const n = name.trim();
  const m = /^section_(\d+)$/.exec(n);
  if (m) return `${words.part} ${m[1]}`;
  if (n === 'default') return '';
  if (n === 'Tab') return words.tabNotes;
  return name;
}

/** Every section's heading, with unnamed sections numbered in order among
 *  themselves ("Part 1", "Part 2", ...), so a sheet of untitled blocks
 *  doesn't show "Part 1" over and over. */
export function sectionHeadings(names: string[], words: { part: string; tabNotes: string }): string[] {
  let n = 0;
  return names.map(name => sectionHeading(name, words) || `${words.part} ${++n}`);
}
