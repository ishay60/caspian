"""Tab staves as music: chords from stacked notes, and a melody line.

Prototype. It reads the notes a tab gives and says what they are in the key;
it does not change how chord sheets are parsed. A column of three or more
different notes is named as a chord; the top note of each column is taken as
the melody, the way chord-melody arrangements put the tune on top.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from caspian.models.key import Key
from caspian.parsing.tab_reader import TabStaff, midi_name
from caspian.theory.chord_naming import name_chord
from caspian.theory.pitch import is_flat_key, note_name_in_key

_DEGREE_NAMES = {0: "1", 1: "b2", 2: "2", 3: "b3", 4: "3", 5: "4", 6: "#4", 7: "5", 8: "b6", 9: "6", 10: "b7", 11: "7"}


@dataclass
class TabEventSummary:
    bar: int
    notes: list[str]                 # note names with octave, low to high ("E3", "C4")
    frets: list[str]                 # "string:fret" for each note, as on the staff ("2:1")
    chord: str | None = None         # the chord the stacked notes make, if any
    melody: str | None = None        # the top note, spelled in the key
    degree: str | None = None        # the melody note's degree in the key ("3", "b7")
    techniques: list[str] = field(default_factory=list)
    top_midi: int = 0                # the top note as a MIDI number
    # Set by melody_against_chords: the chord sounding under the note, the key
    # that chord sits in (the bar's local key), and what the top note is to each.
    over_chord: str | None = None
    local_key: str | None = None     # "G major"
    key_degree: str | None = None    # the melody note's degree in local_key
    in_key: bool | None = None       # the melody note is in local_key's scale
    chord_role: str | None = None    # "R", "3", "5", "7" for chord tones; "9", "b9", "#11", "13" ... otherwise
    position: float = 0.0            # where the column falls in its bar, 0 to 1 (from the spacing)


@dataclass
class MelodyFit:
    """How the tab's top line sits against the harmony, bar by bar."""
    notes: int = 0                   # melody notes checked
    in_key: int = 0                  # of those, in their bar's local key
    chord_tones: int = 0             # of those, a note of the chord under it
    outside: list[str] = field(default_factory=list)   # "C over Bb7 (bar 4, 9)"


@dataclass
class TabSummary:
    tuning: list[str]                # open strings, top line first
    bars: int
    repeat: int
    events: list[TabEventSummary] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)   # the staff as written
    melody_fit: MelodyFit | None = None

    @property
    def chords(self) -> list[str]:
        """The chords the staff spells, without repeating one held over several columns."""
        out: list[str] = []
        for ev in self.events:
            if ev.chord and (not out or out[-1] != ev.chord):
                out.append(ev.chord)
        return out


def summarize_staff(staff: TabStaff, key: Key | None) -> TabSummary:
    # A flat key spells every chord with flats; otherwise guess per chord (Bb7, C#m7).
    flats = True if key and is_flat_key(key.root_name) else None
    summary = TabSummary(
        tuning=[midi_name(m) for m in staff.tuning], bars=staff.bars, repeat=staff.repeat,
        lines=staff.lines,
    )
    for ev in staff.events:
        notes = sorted(ev.notes, key=lambda n: n.midi)
        midis = [n.midi for n in notes]
        top = notes[-1].midi
        if key:
            melody = note_name_in_key(top % 12, key.scale_pitches, key.mode, key_root_name=key.root_name)
            degree = _DEGREE_NAMES[(top - key.root) % 12]
        else:
            melody, degree = midi_name(top)[:-1], None
        summary.events.append(TabEventSummary(
            bar=ev.bar,
            position=ev.position,
            notes=[midi_name(m) for m in midis],
            frets=[f"{n.string}:{n.fret}" for n in notes],
            chord=name_chord(midis, prefer_flats=flats),
            melody=melody,
            degree=degree,
            techniques=[n.technique for n in notes if n.technique],
            top_midi=top,
        ))
    return summary


# A note's name over a chord, by semitones above the chord's root. Chord tones
# get their chord-degree name; the rest are named as extensions (9, 11, 13) with
# the alterations jazz uses on dominants: b9, #9, #11, b13
# (https://en.wikipedia.org/wiki/Altered_chord).
_OVER_ROOT = {0: "R", 1: "b9", 2: "9", 3: "#9", 4: "3", 5: "11", 6: "#11", 7: "5", 8: "b13", 9: "13", 10: "b7", 11: "7"}
_CHORD_TONE_OVER_ROOT = {0: "R", 3: "b3", 4: "3", 6: "b5", 7: "5", 8: "#5", 9: "6", 10: "b7", 11: "7"}


def key_label(key: Key) -> str:
    mode = "minor" if "minor" in key.mode else key.mode.replace("_", " ")
    return f"{key.root_name} {mode}"


def _role_over(pitch: int, chord) -> tuple[str, bool]:
    interval = (pitch - chord.root) % 12
    if pitch % 12 in chord.pitches:
        return _CHORD_TONE_OVER_ROOT.get(interval, _OVER_ROOT[interval]), True
    return _OVER_ROOT[interval], False


def melody_against_chords(summaries: list[TabSummary], section, home: Key) -> None:
    """Check each staff's top notes against the chord under them and that chord's key.

    Only for a tab whose chords were read from its own stacked notes: then the
    section's chords are the staff's chords in order, so every note knows its
    chord exactly. A note before the first chord is left unchecked.
    """
    chords = section.chords
    index = -1
    last: str | None = None
    offset = 0
    for summary in summaries:
        fit = MelodyFit()
        for ev in summary.events:
            if ev.chord and ev.chord != last:
                index += 1
                last = ev.chord
            if index < 0 or index >= len(chords) or not ev.notes:
                continue
            ca = chords[index]
            key = ca.local_key or section.key or home
            top = ev.top_midi
            ev.over_chord = ca.chord.symbol
            ev.local_key = key_label(key)
            ev.key_degree = _DEGREE_NAMES[(top - key.root) % 12]
            ev.in_key = top % 12 in key.scale_pitches
            ev.chord_role, tone = _role_over(top, ca.chord)
            fit.notes += 1
            fit.in_key += ev.in_key
            fit.chord_tones += tone
            if not ev.in_key:
                name = _spell_over(top % 12, ca.chord.root_name, ev.chord_role)
                fit.outside.append(f"{name} over {ca.chord.symbol} (bar {offset + ev.bar + 1}, {ev.chord_role})")
        summary.melody_fit = fit
        offset += summary.bars



_LETTERS = "CDEFGAB"
_NATURAL = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_STEPS = {"R": 0, "9": 1, "3": 2, "11": 3, "5": 4, "13": 5, "6": 5, "7": 6}


def _spell_over(pitch: int, root_name: str, role: str) -> str:
    """Spell a note by its degree over the chord root: b9 over D is Eb, #11 over C is F#."""
    letter = _LETTERS[(_LETTERS.index(root_name[0]) + _STEPS[role.lstrip("b#")]) % 7]
    diff = (pitch - _NATURAL[letter] + 6) % 12 - 6
    return letter + ("#" * diff if diff > 0 else "b" * -diff)
