"""Multi-step priority chord parser.

Parses chord symbols like "Am/E", "D#dim", "Bm7b5" into Chord objects.
Uses a priority-ordered suffix list to resolve ambiguity (e.g. Am7 = minor7, not A + m7).
"""

from __future__ import annotations

import re

from caspian.models.chord import Chord, ChordQuality, QUALITY_INTERVALS
from caspian.parsing.tab4u_normalize import normalize_chord_symbol
from caspian.theory.pitch import parse_note_name

# Priority-ordered suffix → ChordQuality mapping.
# Longer/more specific patterns first to avoid ambiguous matches.
# Matched as a prefix of the suffix; whatever follows must match _EXTENSIONS.
_SUFFIX_PRIORITY: list[tuple[str, ChordQuality]] = [
    ("m7b5", ChordQuality.HALF_DIMINISHED),
    ("ø", ChordQuality.HALF_DIMINISHED),
    ("maj7", ChordQuality.MAJOR7),
    ("maj9", ChordQuality.MAJOR7),
    ("maj13", ChordQuality.MAJOR7),
    ("maj", ChordQuality.MAJOR),
    # Lead-sheet spellings of the same chords: Maj7, Ma7, Δ7 or Δ for major
    # seventh, − or - for minor (C−7 = Cm7)
    # (https://en.wikipedia.org/wiki/Chord_names_and_symbols_(popular_music)).
    ("Maj7", ChordQuality.MAJOR7),
    ("Maj9", ChordQuality.MAJOR7),
    ("Maj13", ChordQuality.MAJOR7),
    ("Ma7", ChordQuality.MAJOR7),
    ("Maj", ChordQuality.MAJOR),
    ("Δ7", ChordQuality.MAJOR7),
    ("Δ9", ChordQuality.MAJOR7),
    ("Δ", ChordQuality.MAJOR7),
    ("−7b5", ChordQuality.HALF_DIMINISHED),
    ("-7b5", ChordQuality.HALF_DIMINISHED),
    ("−7", ChordQuality.MINOR7),
    ("-7", ChordQuality.MINOR7),
    ("−", ChordQuality.MINOR),
    ("-", ChordQuality.MINOR),
    ("min7", ChordQuality.MINOR7),
    ("min", ChordQuality.MINOR),
    ("dim7", ChordQuality.DIMINISHED7),
    ("dim", ChordQuality.DIMINISHED),
    ("aug", ChordQuality.AUGMENTED),
    ("7sus4", ChordQuality.DOMINANT7SUS4),
    ("sus4", ChordQuality.SUSPENDED4),
    ("7sus", ChordQuality.DOMINANT7SUS4),
    ("sus2", ChordQuality.SUSPENDED2),
    ("sus", ChordQuality.SUSPENDED4),
    ("°", ChordQuality.DIMINISHED),
    ("m7", ChordQuality.MINOR7),
    ("m9", ChordQuality.MINOR7),
    ("m11", ChordQuality.MINOR7),
    ("m13", ChordQuality.MINOR7),
    ("m6", ChordQuality.MINOR6),
    # Minor-major seventh: Cm(maj7), CmMaj7, CmM7, Cm/M7, Cminmaj7, C−Δ7
    # (parentheses are dropped before matching, so "m(maj7)" reads as "mmaj7").
    ("mmaj7", ChordQuality.MINOR_MAJOR7),
    ("mmaj9", ChordQuality.MINOR_MAJOR7),
    ("mMaj7", ChordQuality.MINOR_MAJOR7),
    ("mMaj9", ChordQuality.MINOR_MAJOR7),
    ("mM7", ChordQuality.MINOR_MAJOR7),
    ("mM9", ChordQuality.MINOR_MAJOR7),
    ("minmaj7", ChordQuality.MINOR_MAJOR7),
    ("mΔ7", ChordQuality.MINOR_MAJOR7),
    ("mΔ", ChordQuality.MINOR_MAJOR7),
    ("−Δ7", ChordQuality.MINOR_MAJOR7),
    ("-Δ7", ChordQuality.MINOR_MAJOR7),
    ("−Δ", ChordQuality.MINOR_MAJOR7),
    ("-Δ", ChordQuality.MINOR_MAJOR7),
    ("m", ChordQuality.MINOR),
    ("7", ChordQuality.DOMINANT7),
    ("9", ChordQuality.DOMINANT7),
    ("11", ChordQuality.DOMINANT7),
    ("13", ChordQuality.DOMINANT7),
    ("6", ChordQuality.MAJOR6),
    ("+", ChordQuality.AUGMENTED),
    ("M7", ChordQuality.MAJOR7),
    ("", ChordQuality.MAJOR),
]

# Extensions/alterations allowed after the quality: add9, b9, #11, 5, alt.
_EXTENSIONS = re.compile(r"(?:add\d+|[b#]\d+|\d+|alt)*")


# Brazilian chord symbols (cifras), as on old UG sheets of Jobim songs: 7M is
# a major seventh and º (or o) a diminished seventh
# (https://revistas.ufg.br/musica/article/download/23528/13813: "C7M Cm7M",
# "Cº"); numbers after a slash are tensions, not a bass note: F#m7/5b is
# F#m7(b5), E7/9b is E7(b9), F7/5+ is F7(#5), A6/7 is A7 with a sixth (13).
_SLASH_TENSION = re.compile(r"/((?:\d{1,2}[b+#-]?|[b#]\d{1,2})(?:/(?:\d{1,2}[b+#-]?|[b#]\d{1,2}))*)$")
_TENSION = re.compile(r"(\d{1,2})([b+#-]?)|([b#])(\d{1,2})")


def _brazilian(symbol: str) -> str:
    m = re.match(r"([A-G][#b]?)(.*)", symbol)
    if not m:
        return symbol
    root, rest = m.groups()
    bass = ""
    slash = rest.rfind("/")
    if slash >= 0 and re.fullmatch(r"[A-G][#b]?", rest[slash + 1:]):
        rest, bass = rest[:slash], rest[slash:]
    tensions = _SLASH_TENSION.search(rest)
    if tensions:
        head = rest[:tensions.start()]
        parts = []
        for t in tensions.group(1).split("/"):
            tm = _TENSION.fullmatch(t)
            if not tm:
                return symbol
            num = tm.group(1) or tm.group(4)
            acc = tm.group(2) or tm.group(3) or ""
            acc = {"-": "b", "+": "#"}.get(acc, acc)
            parts.append((num, acc))
        nums = [n for n, _ in parts]
        if head in ("6", "7") and sorted([head] + nums) == ["6", "7"]:
            head, parts = "13", []          # 6/7 or 7/6: a seventh chord with a sixth
        elif head == "6" and nums == ["9"]:
            parts = [("9", "")]             # 6/9 keeps its ninth
        rest = head + "".join(acc + num if acc else num if head and not head.endswith(("6",)) else "add" + num
                              for num, acc in parts)
    rest = re.sub(r"^m7M", "mM7", rest)
    rest = re.sub(r"^7M", "maj7", rest)
    # "o" for º, but not where root + "o" is a lyric word ("Do", "Go", "Bo").
    if rest == "º" or (rest == "o" and root not in ("D", "G", "B")):
        rest = "dim7"
    return root + rest + bass


def parse_chord(symbol: str) -> Chord:
    """Parse a chord symbol string into a Chord object.

    Raises ValueError if the symbol cannot be parsed.
    """
    original = symbol.strip()
    if not original:
        raise ValueError("Empty chord symbol")

    # Step 0: tab4u normalization
    normalized = normalize_chord_symbol(original)

    # "Cm/M7" is a way to write Cm(maj7), not Cm over a bass note "M7".
    normalized = normalized.replace("m/M7", "mM7")

    normalized = _brazilian(normalized)

    # Tab4u writes Esus4 as "E4": its own chord diagram for E4 is 0-2-2-2-0-0,
    # E B E A B E, the notes E A B (Livin' on a Prayer on tab4u.com). A bare
    # 4 after the root would otherwise be dropped and read as plain E.
    normalized = re.sub(r"^([A-G][#b]?)4(?=$|/)", r"\1sus4", normalized)

    # Step 1: Split off /bass if present (only when right part is a note name, e.g. Am/G)
    bass_name_override: str | None = None
    bass_pitch_override: int | None = None
    main = normalized
    if "/" in normalized:
        parts = normalized.rsplit("/", 1)
        main = parts[0]
        bass_str = parts[1]
        try:
            bass_name_override, bass_pitch_override = parse_note_name(bass_str)
        except ValueError:
            # e.g. Dm7/9 — "9" is extension, not bass; parse left part as chord
            main = parts[0]
            bass_name_override = None
            bass_pitch_override = None

    # Step 2: Extract root note
    root_name, root_pitch = parse_note_name(main)
    suffix = main[len(root_name):]

    # Step 3: Match quality prefix; the rest must be extensions.
    # Parenthesized extensions read the same as bare ones: "7(b9,#11)" == "7b9#11".
    flat = re.sub(r"[(),]", "", suffix)
    for sfx, q in _SUFFIX_PRIORITY:
        if flat.startswith(sfx) and _EXTENSIONS.fullmatch(flat[len(sfx):]):
            quality = q
            break
    else:
        raise ValueError(f"Unrecognized chord suffix {suffix!r} in {original!r}")

    # Step 4: Compute pitches
    intervals = QUALITY_INTERVALS[quality]
    if flat == "5":
        # A power chord (E5) is root and fifth only: no third, so it is
        # neither major nor minor (https://en.wikipedia.org/wiki/Power_chord).
        # The quality stays MAJOR for display; the pitches drop the third.
        intervals = [0, 7]
    pitches = tuple(sorted(set((root_pitch + i) % 12 for i in intervals)))

    # Step 5: Determine bass
    bass_pitch = bass_pitch_override if bass_pitch_override is not None else root_pitch
    bass_name = bass_name_override if bass_name_override is not None else root_name

    return Chord(
        symbol=original,
        root=root_pitch,
        root_name=root_name,
        quality=quality,
        bass=bass_pitch,
        bass_name=bass_name,
        pitches=pitches,
    )
