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


@dataclass
class TabSummary:
    tuning: list[str]                # open strings, top line first
    bars: int
    repeat: int
    events: list[TabEventSummary] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)   # the staff as written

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
            notes=[midi_name(m) for m in midis],
            frets=[f"{n.string}:{n.fret}" for n in notes],
            chord=name_chord(midis, prefer_flats=flats),
            melody=melody,
            degree=degree,
            techniques=[n.technique for n in notes if n.technique],
        ))
    return summary
