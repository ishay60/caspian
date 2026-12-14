"""Key detection from chord progressions.

Uses user-provided key as override, with auto-detect as fallback.
Auto-detect scores each key on: share of diatonic chords, share of tonic
chords, first/last chord on the tonic, and V→I cadences (see _auto_detect_key).
"""

from __future__ import annotations

from collections import Counter
from itertools import pairwise

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.pitch import note_name
from caspian.theory.scales import is_diatonic


def detect_key(
    chords: list[Chord],
    user_key: str | None = None,
    user_mode: str | None = None,
) -> Key:
    """Detect or validate the key of a chord progression.

    If user_key is provided, use it as the override.
    Otherwise, auto-detect from the chords.
    """
    if user_key:
        root_name = user_key.rstrip("m")  # Handle "Am" → "A"
        mode = user_mode or _guess_mode_from_key_string(user_key)
        return Key.from_name(root_name, mode)

    return _auto_detect_key(chords)


def _guess_mode_from_key_string(key_str: str) -> str:
    """Guess mode from a key string like 'Am', 'C', 'Dm'."""
    key_str = key_str.strip()
    if key_str.endswith("m") and not key_str.endswith("#m"):
        return "natural_minor"
    if len(key_str) >= 2 and key_str[-1] == "m" and key_str[-2] != "#" and key_str[-2] != "b":
        return "natural_minor"
    return "major"


def _preferred_name(pitch: int, chords: list[Chord]) -> str:
    """Pick the enharmonic spelling most used in the input chords for a pitch class.

    For example, if input has Bbm, Ebm, Db — pitch 10 appears as "Bb" not "A#".
    Falls back to sharp spelling if no input chords use that root.
    """
    pitch = pitch % 12
    counts: Counter[str] = Counter()
    for c in chords:
        if c.root % 12 == pitch:
            counts[c.root_name] += 1
    if counts:
        return counts.most_common(1)[0][0]
    return note_name(pitch)


_MINOR_QUALITIES = {ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7}
_MAJOR_QUALITIES = {
    ChordQuality.MAJOR, ChordQuality.MAJOR7, ChordQuality.MAJOR6,
    ChordQuality.SUSPENDED2, ChordQuality.SUSPENDED4,
}
# A blues sits on dominant sevenths: A7 is the tonic of a blues in A.
_MAJOR_TONIC_QUALITIES = _MAJOR_QUALITIES | {ChordQuality.DOMINANT7}


def _fits(chord: Chord, key: Key) -> bool:
    """Whether a chord supports a key: diatonic, or a dominant seventh on a
    degree whose triad is major (I7 and IV7 of a blues, VI7 in minor). Those
    sevenths are not diatonic, but a sheet full of them is still in that key."""
    if is_diatonic(chord, key):
        return True
    if chord.quality != ChordQuality.DOMINANT7:
        return False
    triad = {chord.root % 12, (chord.root + 4) % 12, (chord.root + 7) % 12}
    return triad <= set(key.scale_pitches)



def _supports(chord: Chord, key: Key) -> bool:
    """_fits, plus the major V(7) of a minor key, which is that key's own
    dominant (harmonic minor): A in D minor ("Atur Mitzchech": Dm C F Gm E A
    Dm) is evidence for D minor, not against it."""
    if _fits(chord, key):
        return True
    return (
        key.mode == "natural_minor" and chord.root % 12 == (key.root + 7) % 12
        and chord.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
    )


def _is_tonic(chord: Chord, pitch: int, mode: str) -> bool:
    if chord.root % 12 != pitch:
        return False
    # A power chord (E5) has no third: it is the tonic of E major and E minor
    # alike, and the other chords decide the mode.
    if chord.is_power:
        return True
    qualities = _MINOR_QUALITIES if mode == "natural_minor" else _MAJOR_TONIC_QUALITIES
    return chord.quality in qualities


def score_keys(chords: list[Chord]) -> dict[tuple[int, str], float]:
    """Score every major and natural-minor key against the chords.

    Every term is a share of the chords (0..1) or a capped count, so a 300-chord
    song weighs the evidence the same way as a 16-chord one. (Counting one
    point per diatonic chord let length swamp the tonic: יום שישי חזר, Am,
    came out E minor because its many Dorian D chords also fit E minor.)

    Keys are (pitch_class, mode), which avoids Bb/A# vote-splitting.
    """
    n = len(chords)
    scores: dict[tuple[int, str], float] = {}
    for pitch in range(12):
        for mode in ("major", "natural_minor"):
            try:
                key = Key.from_name(note_name(pitch), mode)
            except ValueError:
                continue
            fit = sum(1 for c in chords if _supports(c, key)) / n
            tonic = sum(1 for c in chords if _is_tonic(c, pitch, mode)) / n
            # V(7) → I resolutions into this tonic
            cadences = sum(
                1 for a, b in pairwise(chords)
                if a.root % 12 == (pitch + 7) % 12
                and a.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
                and _is_tonic(b, pitch, mode)
            )
            scores[(pitch, mode)] = (
                4 * fit
                + 6 * tonic
                + 1.5 * _is_tonic(chords[0], pitch, mode)
                + 1.5 * _is_tonic(chords[-1], pitch, mode)
                + 2 * min(cadences, 3) / 3
            )
    return scores


# How far below the best key a site's stated key may score before the chords
# overrule it.
_STATED_KEY_GAP = 3.0


def stated_key_is_plausible(
    chords: list[Chord], key_name: str, section_ends: list[Chord] | None = None,
    sections: list[list[Chord]] | None = None,
) -> bool:
    """Whether a key a chord site states (UG's "tonality") agrees with the chords.

    The site's key is typed in by whoever posted the sheet. On UG's "Atur
    Mitzchech" it says G minor for a song that is Dm C F Gm E A Dm, so every
    numeral came out a fifth off. A stated key that scores far below the best
    key for the chords is dropped and the key is found from the chords.
    """
    if not chords or not key_name:
        return True
    mode = _guess_mode_from_key_string(key_name)
    try:
        stated = Key.from_name(key_name.rstrip("m"), mode)
    except ValueError:
        return True
    scores = score_keys(chords)
    best = max(scores, key=scores.__getitem__)
    stated_at = (stated.root % 12, mode)
    if scores[best] - scores.get(stated_at, 0.0) >= _STATED_KEY_GAP:
        return False
    if _tonic_is_power(chords, stated_at[0]) and _mode_by_fit(chords, scores, stated_at) != stated_at:
        # A key that power chords never show the third of: UG's "E" for Iron
        # Man, whose E is always E5 and whose chords fit E minor (B5 D5 E5 G5).
        return False
    if sections and not _sections_agree(sections, stated_at):
        return False
    if _dominant_side_instead(chords, stated_at):
        # A sheet that names the IV it dwells on (Time After Time "F").
        return False
    return not _relative_rules_instead(chords, stated_at, best, section_ends or [])


# A stated key that the sections holding at least this share of the chords
# don't read in, while another key holds more, is dropped.
_SECTION_SHARE = 1 / 3
# ... unless more than this share of the sections start on its tonic.
_TONIC_REST_SHARE = 1 / 4


def _sections_agree(sections: list[list[Chord]], stated: tuple[int, str]) -> bool:
    """Whether the song's sections, read on their own, bear out the stated key.

    UG states D for Fade to Black; reading its sections on their own is how a
    teacher would check that. Each section of four or more chords is read on
    its own; when the stated key (or its relative, which shares its notes)
    holds under a third of those chords, another key holds more, and few
    sections start on the stated tonic, the stated key goes and the chords
    decide.
    """
    return key_by_sections(sections, stated, ends_home=True) is None


def key_by_sections(
    sections: list[list[Chord]], key: tuple[int, str], ends_home: bool = False,
) -> tuple[int, str] | None:
    """The key most of the song's sections read in, when it isn't this one.

    Each section of four or more chords is read on its own and weighted by its
    chord count. When this key (or its relative, which shares its notes) holds
    under a third of those chords, another key holds more, and no more than a
    quarter of the sections start on this key's tonic, that other key is
    returned; otherwise None. With ends_home, that other key must also be
    where at least half of its own sections come to rest (end on its tonic):
    a jazz verse that opens on ii-V's (Stella by Starlight) or a verse that
    circles F#m C#m before landing on E (And I Love Her) reads in a key it
    never rests in.

    Sections that start on the tonic (Sweet Home Alabama's D C G, Oye Como
    Va's Am7 D7) keep it whatever key their chords alone suggest: modal songs
    read as their relative major. Livin' on a Prayer's whole-sheet count
    leaned to C (its many C chords, an F-heavy final chorus a third up and a
    sheet ending on C), though its sections open on Em and read E minor.
    """
    weight: dict[tuple[int, str], int] = {}
    rests: dict[tuple[int, str], list[bool]] = {}
    total = 0
    starts = 0
    counted = 0
    for chords in sections:
        if len(chords) < _MIN_SECTION_CHORDS:
            continue
        counted += 1
        if chords[0].root % 12 == key[0]:
            starts += 1
        k = _auto_detect_key(chords)
        at = (k.root % 12, k.mode)
        weight[at] = weight.get(at, 0) + len(chords)
        rests.setdefault(at, []).append(_is_tonic(chords[-1], at[0], at[1]))
        total += len(chords)
    if not total or starts > counted * _TONIC_REST_SHARE:
        return None
    pitch, mode = key
    rel = ((pitch + 3) % 12, "major") if mode == "natural_minor" else ((pitch + 9) % 12, "natural_minor")
    held = weight.get(key, 0) + weight.get(rel, 0)
    top_key = max(weight, key=weight.__getitem__)
    if held >= total * _SECTION_SHARE or weight[top_key] <= held:
        return None
    if ends_home and sum(rests[top_key]) * 2 < len(rests[top_key]):
        return None
    return top_key


def _tonic_is_power(chords: list[Chord], pitch: int) -> bool:
    """Whether chords on this root are mostly power chords (no third).

    Then neither the stated key nor the chords on the tonic say major or
    minor, and the scale the other chords fit decides. Where the tonic chord
    shows its third (Michelle's E, with many borrowed minor chords), the
    stated mode stands.
    """
    on_root = [c for c in chords if c.root % 12 == pitch]
    if not on_root:
        return False
    return sum(1 for c in on_root if c.is_power) * 3 >= len(on_root) * 2


def _relative_rules_instead(
    chords: list[Chord], stated: tuple[int, str], best: tuple[int, str], ends: list[Chord],
) -> bool:
    """Whether the chords settle on the stated key's relative instead.

    The relative major and minor share every note, so only where the music
    comes to rest tells them apart. UG states E minor for Wish You Were Here,
    but every section and the song end on G, and Hooktheory puts the verse in
    G major (https://www.hooktheory.com/theorytab/view/pink-floyd/wish-you-were-here).
    The relative wins only when it already scores higher, the last chord is
    its tonic, and more sections end on its tonic than on the stated one.
    """
    s_pitch, s_mode = stated
    b_pitch, b_mode = best
    if s_mode == b_mode:
        return False
    rel = (s_pitch + 3) % 12 if s_mode == "natural_minor" else (s_pitch + 9) % 12
    if b_pitch != rel or not chords:
        return False
    if not _is_tonic(chords[-1], b_pitch, b_mode):
        return False
    on_best = sum(_is_tonic(c, b_pitch, b_mode) for c in ends)
    on_stated = sum(_is_tonic(c, s_pitch, s_mode) for c in ends)
    return on_best > on_stated and on_best * 2 > len(ends)


def _auto_detect_key(chords: list[Chord]) -> Key:
    """Score every major and natural-minor key; the best wins."""
    if not chords:
        return Key.from_name("C", "major")
    scores = score_keys(chords)
    best_pitch, best_mode = _mode_by_fit(chords, scores, max(scores, key=scores.__getitem__))
    if _dominant_side_instead(chords, (best_pitch, best_mode)):
        best_pitch = (best_pitch + 7) % 12
    elif _minor_above_instead(chords, (best_pitch, best_mode)):
        best_pitch, best_mode = (best_pitch + 2) % 12, "natural_minor"
    return Key.from_name(_preferred_name(best_pitch, chords), best_mode)


def _minor_above_instead(chords: list[Chord], best: tuple[int, str]) -> bool:
    """Whether a major key the chords lean on is really VII of the minor key a
    whole step up.

    Minor-key rock (i VI VII) dwells on VII: Livin' on a Prayer's last
    choruses, Gm Eb F Bb Eb F Gm Eb F F Bb Eb F, read F major (F five times,
    ending on F) though Eb has no place in F major; every chord fits G minor,
    the passage opens on Gm, and Hooktheory has the outro in G minor
    (https://hooktheory.com/theorytab/view/bon-jovi/living-on-a-prayer).
    The minor key a step up wins when it fits every chord, the passage opens
    on its tonic, and the major key leaves two or more chords unfitted.
    """
    pitch, mode = best
    if mode != "major" or not chords:
        return False
    up = Key.from_name(note_name((pitch + 2) % 12), "natural_minor")
    if not _is_tonic(chords[0], up.root % 12, "natural_minor"):
        return False
    if not all(_supports(c, up) for c in chords):
        return False
    here = Key.from_name(note_name(pitch), "major")
    return sum(1 for c in chords if not _supports(c, here)) >= _IV_EVIDENCE


# How often the chords that rule out the IV-centred reading must appear.
_IV_EVIDENCE = 2
# The key a fifth up may leave this share of the chords unfitted (one
# borrowed iv, like Sweet Home Chicago's intro Am).
_UP_MISFIT_SHARE = 0.05


def _dominant_side_instead(chords: list[Chord], best: tuple[int, str]) -> bool:
    """Whether a major key the chords lean on is really IV of the key a fifth up.

    The tonic count favours the chord a sheet dwells on, and some songs dwell
    on IV. Time After Time's verse is F C F C ... F G Em F, so F major won,
    though Em has no place in F major or F minor; every chord fits C major,
    where the verse is IV I and IV V iii IV, and Hooktheory has the whole song
    in C (https://www.hooktheory.com/theorytab/view/cyndi-lauper/time-after-time).
    A 12-bar blues whose lines end on the IV chord does the same: Sweet Home
    Chicago's E5 A5 E5 A7 E5 B7 A7 read A, though B7 -> A7 is the blues V7-IV7
    (https://en.wikipedia.org/wiki/Twelve-bar_blues). The key a fifth up wins
    when it fits nearly every chord and the leaning key is left with at least two
    such chords: minor triads foreign to both its modes, or a dominant seventh
    on its 2nd degree falling to its tonic.
    """
    pitch, mode = best
    if mode != "major":
        return False
    up = Key.from_name(note_name((pitch + 7) % 12), "major")
    if sum(1 for c in chords if not _supports(c, up)) > len(chords) * _UP_MISFIT_SHARE:
        return False
    here = Key.from_name(note_name(pitch), "major")
    minor_here = Key.from_name(note_name(pitch), "natural_minor")
    foreign_minor = sum(
        1 for c in chords
        if c.quality in _MINOR_QUALITIES
        and not _fits(c, here) and not _fits(c, minor_here)
    )
    blues_turn = sum(
        1 for a, b in pairwise(chords)
        if a.quality == ChordQuality.DOMINANT7 and a.root % 12 == (pitch + 2) % 12
        and b.root % 12 == pitch
    )
    return foreign_minor + blues_turn >= _IV_EVIDENCE


# Parallel keys (E major / E minor) within this score of each other...
_PARALLEL_CLOSE = 1.5
# ...are told apart by the share of chords each scale fits, when it differs this much.
_PARALLEL_FIT_GAP = 0.2


def _mode_by_fit(
    chords: list[Chord], scores: dict[tuple[int, str], float], best: tuple[int, str],
) -> tuple[int, str]:
    """Between a key and its parallel, the one whose scale fits the chords.

    E major and E minor share the tonic, so the tonic, first/last-chord and
    cadence terms tie, and one major triad can tip the song. Iron Man (UG:
    "E", then B5 D5 E5 G5 riffs) came out E major though 93% of its chords
    fit E minor and 56% fit E major; Hooktheory reads it E Dorian / B minor
    (https://www.hooktheory.com/theorytab/view/black-sabbath/iron-man). The
    scale is what tells a mode apart, so a much better fit wins a near tie.
    """
    pitch, mode = best
    other = (pitch, "major" if mode == "natural_minor" else "natural_minor")
    if scores[best] - scores.get(other, float("-inf")) > _PARALLEL_CLOSE:
        return best
    try:
        keys = {m: Key.from_name(note_name(pitch), m) for m in ("major", "natural_minor")}
    except ValueError:
        return best
    fit = {m: sum(1 for c in chords if _supports(c, k)) / len(chords) for m, k in keys.items()}
    if fit[other[1]] - fit[mode] >= _PARALLEL_FIT_GAP:
        return other
    return best


# A section needs this many chords before it can be said to be in a key of its own.
_MIN_SECTION_CHORDS = 4
# How much better the section's own key must score than the song's key.
_SECTION_KEY_MARGIN = 2.0
# How many more of the section's chords (as a share) must fit the new key.
_SECTION_FIT_GAIN = 0.1


# Key changes up these many semitones (the "truck driver's" step up).
_STEP_UP = (1, 2, 3)


def _modal_home(chords: list[Chord], home: Key) -> bool:
    """Whether a section that opens on the home tonic stays in the home key's
    Mixolydian (major) or Dorian (minor) colour.

    Sweet Home Alabama is D C G throughout: every section opens on D and the
    C is the Mixolydian bVII, so it is D Mixolydian, not a move to G major
    (https://en.wikipedia.org/wiki/Mixolydian_mode). Reading each section in
    G left a D song with every section in G.
    """
    if home.mode not in ("major", "natural_minor") or not chords:
        return False
    if not _is_tonic(chords[0], home.root % 12, home.mode):
        return False
    try:
        modal = Key.from_name(home.root_name, "mixolydian" if home.mode == "major" else "dorian")
    except ValueError:
        return False
    return all(_fits(c, modal) or _fits(c, home) for c in chords)


def detect_section_key(chords: list[Chord], home: Key) -> Key:
    """The key one section is in: the song's key unless the section clearly leaves it.

    A verse in F inside a song in Bb (Bowie's "Life On Mars?") is analysed in
    F, so its chords read I, iii, ii, IV, V7 and not V, vii, vi, I, II7.

    The bar is high, because a wrong key change mislabels every chord of the
    section: the section needs a few chords, its own key must win by a clear
    margin, more of its chords must fit the new scale, and a key with the same
    notes as the song's key (its relative major or minor) never counts,
    since nothing in the chords has changed.
    """
    if len(chords) < _MIN_SECTION_CHORDS:
        return home
    scores = score_keys(chords)
    best_pitch, best_mode = max(scores, key=scores.__getitem__)
    if _minor_above_instead(chords, (best_pitch, best_mode)):
        best_pitch, best_mode = (best_pitch + 2) % 12, "natural_minor"
    best = Key.from_name(_preferred_name(best_pitch, chords), best_mode)
    if set(best.scale_pitches) == set(home.scale_pitches):
        return home
    if _modal_home(chords, home):
        return home
    home_mode = home.mode if home.mode in ("major", "natural_minor") else (
        "major" if 4 in [(p - home.root) % 12 for p in home.scale_pitches] else "natural_minor"
    )
    home_score = scores.get((home.root, home_mode), 0.0)
    if scores[(best_pitch, best_mode)] - home_score < _SECTION_KEY_MARGIN:
        return home
    n = len(chords)
    best_fit = sum(1 for c in chords if _fits(c, best)) / n
    home_fit = sum(1 for c in chords if _fits(c, home)) / n
    if best_fit - home_fit < _SECTION_FIT_GAIN:
        return home
    # A section that comes home to the tonic through chords borrowed from the
    # parallel key is mixture, not a new key: the
    # bridge of "Every Breath You Take" (G) is Eb F Eb F Eb G, bVI–bVII–I
    # from G minor, not a move to Eb
    # (https://en.wikipedia.org/wiki/Borrowed_chord).
    parallel = Key.from_name(home.root_name, "natural_minor" if home_mode == "major" else "major")
    if chords[-1].root == home.root and \
            sum(1 for c in chords if _fits(c, parallel) or _fits(c, home)) / n >= best_fit:
        return home
    if best.mode != home_mode:
        # A last chorus moved up a half, whole or minor-third step keeps the
        # song's mode: Livin' on a Prayer's final chorus (UG: Bb Eb Fsus4 F
        # ... Gm) shares its notes with Bb major and G minor; the song is in E
        # minor and moves up a minor third, to G minor, as Hooktheory reads it
        # (https://hooktheory.com/theorytab/view/bon-jovi/living-on-a-prayer),
        # not a tritone away to Bb major.
        rel_pitch = (best.root + (9 if best.mode == "major" else 3)) % 12
        if (rel_pitch - home.root) % 12 in _STEP_UP and (best.root - home.root) % 12 not in _STEP_UP \
                and any(_is_tonic(c, rel_pitch, home_mode) for c in chords):
            return Key.from_name(_preferred_name(rel_pitch, chords), home_mode)
    return best
