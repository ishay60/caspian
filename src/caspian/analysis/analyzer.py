"""Pipeline orchestrator: parse key → analyze chords → assemble results.

This is the main analysis entry point. It coordinates all analysis modules.
"""

from __future__ import annotations

from caspian.models.analysis import (
    AnalysisInterpretation, BarAnalysis, Cadence, ChordAnalysis, SectionAnalysis, SongAnalysis,
)
from caspian.models.chord import Chord, ChordQuality
from caspian.models.input import Bar, ChordLyricsLine, SectionInput, SongInput
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord
from caspian.analysis.key_detector import _MIN_SECTION_CHORDS, _fits, _preferred_name, detect_key, detect_section_key, key_by_sections, score_keys
from caspian.analysis.key_split import line_openings, transposed_repeat_key
from caspian.analysis.line_cliche import detect_line_cliches
from caspian.analysis.harmonic_function import detect_cadences, harmonic_function
from caspian.analysis.chromatic_mediant import chromatic_mediant_interpretation
from caspian.analysis.modulation import describe_key_change
from caspian.analysis.key_areas import find_key_areas, find_key_cycle, local_key_for
from caspian.analysis.modal_color import modal_color
from caspian.analysis.modes import detect_mode, signature_positions
from caspian.analysis.roman_numerals import assign_roman_numeral
from caspian.analysis.secondary_dominants import detect_secondary_dominant
from caspian.analysis.borrowed_chords import (
    detect_borrowed_chord,
    rank_source_modes,
    source_confidence,
)
from caspian.analysis.augmented import analyze_augmented
from caspian.analysis.diminished import analyze_diminished
from caspian.analysis.deceptive import detect_deceptive_resolution, is_backdoor_resolution
from caspian.analysis.loops import quiet_loop_deceptives
from caspian.analysis.transposed_repeats import find_key_segments, find_transposed_keys
from caspian.analysis.bass_line import extract_bass_line, detect_chromatic_runs
from caspian.analysis.patterns import detect_patterns
from caspian.theory.scales import is_diatonic
from caspian.theory.pitch import note_name_in_key
from caspian.theory.intervals import interval_semitones, classify_bass_motion
from caspian.theory.voice_leading import common_tones


def analyze_song(song_input: SongInput) -> SongAnalysis:
    """Run the full analysis pipeline on a song input."""
    # Step 1: Parse all chords from all sections (for key detection)
    all_chords: list[Chord] = []
    for section in song_input.sections:
        # Extract chords from legacy format
        for chord_input in section.chords:
            try:
                all_chords.append(parse_chord(chord_input.symbol))
            except ValueError:
                continue
        # Extract chords from bar-based format
        for bar in section.bars:
            for bar_chord in bar.content.chords:
                try:
                    all_chords.append(parse_chord(bar_chord.symbol))
                except ValueError:
                    continue

    # Step 2: Detect key
    key = detect_key(all_chords, user_key=song_input.key or None, user_mode=song_input.key_mode)
    if not song_input.key:
        # A key found from the whole sheet that most sections, read on their
        # own, don't bear out gives way to the key they do.
        by_sections = key_by_sections(
            [_section_chords(section) for section in song_input.sections],
            (key.root % 12, key.mode), ends_home=True)
        if by_sections:
            key = Key.from_name(_preferred_name(by_sections[0], all_chords), by_sections[1])

    # Step 3: Analyze each section in its own key (the song's key unless the
    # section clearly modulates), noting where the key changes.
    analyzed_sections: list[SectionAnalysis] = []
    prev_key = key
    prev_chords: list[Chord] = []
    sung: list[tuple[str, Chord, Key]] = []   # lines analysed so far, for repeats
    modulated_up = False   # the last section moved up through keys
    # A section's chord shape -> (its first root, its key), for repeats.
    seen_keys: dict[tuple, tuple[int, Key]] = {}
    section_chords = [_section_chords(section) for section in song_input.sections]
    # Each section's own key before neighbours are compared.
    own_keys = [
        detect_section_key(c, key) if len(c) >= _MIN_SECTION_CHORDS else None
        for c in section_chords
    ]
    for index, section in enumerate(song_input.sections):
        chords = section_chords[index]
        if not chords:
            section_key = prev_key
        elif len(chords) < _MIN_SECTION_CHORDS:
            # Too few chords to find a key of their own: they stay in the key
            # before them when they fit it as well as the song's key ("Bbm Ab"
            # after a chorus in Bb minor), rather than jump back home.
            section_key = prev_key if _fit_count(chords, prev_key) >= _fit_count(chords, key) else key
        else:
            section_key = detect_section_key(chords, key)
            if modulated_up and _same_key(section_key, key) and not _same_key(prev_key, key) \
                    and _fit_count(chords, prev_key) >= _fit_count(chords, key):
                # After a chorus that moved up key by key, the song ends in
                # the last key, not back home (Love On Top's outro).
                section_key = prev_key
            following = own_keys[index + 1] if index + 1 < len(own_keys) else None
            section_key = _neighbour_key(chords, section_key, key, [following, prev_key])
        section_key = _repeat_key(section, chords, section_key, sung)
        shape = _chord_shape(chords)
        if len(chords) >= _MIN_SECTION_CHORDS and shape in seen_keys:
            # The same chords as an earlier section are in the same key: Fade to
            # Black's second "Am C G Em" pre-verse came out C major after an
            # instrumental, though the first one read A minor. The same chords
            # moved up are in that key moved up: שבט אחים ואחיות's verse
            # Am Dm C F (A minor) comes back as A#m D#m C# F#, Bb minor.
            earlier_root, earlier_key = seen_keys[shape]
            section_key = _transpose_key(earlier_key, (chords[0].root - earlier_root) % 12, chords)
        elif len(chords) >= _MIN_SECTION_CHORDS:
            seen_keys[shape] = (chords[0].root, section_key)
        sung.extend((w, c, section_key) for w, c in line_openings(section))
        section_analysis = analyze_section(section, section_key)
        areas = section_analysis.key_areas
        if areas and all(a.approach == "none" for a in areas) and areas[0].start == 0 \
                and not _same_key(areas[0].key, section_key):
            # A chorus moved up key by key: the section starts in its first key.
            section_key = areas[0].key
            section_analysis = analyze_section(section, section_key)
        if chords and not _same_key(section_key, prev_key):
            section_analysis.key_change = describe_key_change(
                prev_key, section_key, prev_chords, chords,
            )
        if chords:
            prev_key, prev_chords = section_key, chords
            modulated_up = bool(section_analysis.key_areas) and all(
                a.approach == "none" for a in section_analysis.key_areas)
            if modulated_up:
                # The section ends in its last key area (a chorus moved up).
                prev_key = section_analysis.key_areas[-1].key
        analyzed_sections.append(section_analysis)

    # Chords of the sections in the song's own key only: a chorus moved up a
    # step would otherwise count as chords outside the key.
    home_chords = [
        ca.chord for s in analyzed_sections
        if s.key is None or _same_key(s.key, key)
        for ca in s.chords
    ]
    song_mode = detect_mode(home_chords, key)
    _mark_modes(analyzed_sections, key, song_mode)
    return SongAnalysis(
        title=song_input.title,
        artist=song_input.artist,
        key=key,
        sections=analyzed_sections,
        modal_color=modal_color(home_chords, key),
        mode=song_mode,
    )


def _mark_modes(sections: list[SectionAnalysis], key: Key, song_mode) -> None:
    """Each section's own mode, and the chords that show the mode it is heard in.

    A section in the song's key and mode shows the song's signature chords; a
    section with a mode of its own (a Freygish verse in a minor song) shows
    its own and names it.
    """
    for s in sections:
        chords = [ca.chord for ca in s.chords]
        own = detect_mode(chords, s.key or key)
        in_home = s.key is None or _same_key(s.key, key)
        if own is not None and own.mode == "aeolian" and in_home:
            # Aeolian is the natural minor the key already names: a section
            # says it only when it is in a key of its own.
            own = None
        if own is not None and not (song_mode and in_home and own.mode == song_mode.mode
                                    and own.tonic == song_mode.tonic):
            s.mode = own
            reading, positions = own, own.positions
        elif song_mode is not None and in_home:
            reading, positions = song_mode, signature_positions(chords, song_mode)
        else:
            continue
        for i in positions:
            s.chords[i].mode_signature = reading.mode


# A key change shown by a repeated line wins over the chord count when the
# chords leave the two keys this close (the bar a section's own key must
# clear to count as a key change at all).
_REPEAT_KEY_MARGIN = 2.0


def _repeat_key(section: SectionInput, chords: list[Chord], found: Key, sung) -> Key:
    """The section's key, corrected when it sings an earlier line in another key.

    Chords alone can leave a passage between close keys (Bb minor, Ab major
    and Db major share six notes); a line of the song coming back on the same
    chord moved up a half step settles it.
    """
    if len(chords) < 4 or not sung:
        return found
    moved = transposed_repeat_key(section, sung)
    if moved is None or _same_key(moved, found):
        return found
    scores = score_keys(chords)
    mode = moved.mode if moved.mode in ("major", "natural_minor") else None
    if mode is None:
        return found
    if max(scores.values()) - scores[(moved.root, mode)] > _REPEAT_KEY_MARGIN:
        return found
    return moved


def _fit_count(chords: list[Chord], key: Key) -> int:
    return sum(1 for c in chords if _fits(c, key))


def _chord_shape(chords: list[Chord]) -> tuple:
    """The chords as intervals from the first root plus qualities, so a
    section and the same section moved up a step have the same shape."""
    if not chords:
        return ()
    first = chords[0].root
    return tuple(((c.root - first) % 12, c.quality, (c.bass - first) % 12, len(c.pitches)) for c in chords)


def _transpose_key(key: Key, steps: int, chords: list[Chord]) -> Key:
    """The key moved up by steps half steps, spelled as the chords spell it."""
    if steps == 0:
        return key
    pitch = (key.root + steps) % 12
    return Key.from_name(_preferred_name(pitch, chords), key.mode)


def _neighbour_key(chords: list[Chord], found: Key, home: Key, neighbours: list[Key | None]) -> Key:
    """A section that left the home key takes a neighbour's key when its chords
    fit that key just as well.

    A vamp of two chords a fourth apart reads either way: D G is V–I in G or
    I–IV in D. In "My Girl" the last verse is D G after the song has moved up
    to D, and the chorus that follows is in D, so the verse is I–IV in D, as
    the C F of the first verse was I–IV in C.
    """
    if not chords or _same_key(found, home):
        return found
    fit = _fit_count(chords, found)
    for other in neighbours:
        if other is None or _same_key(other, found) or _same_key(other, home):
            continue
        if _fit_count(chords, other) >= fit:
            return other
    return found


def _section_chords(section: SectionInput) -> list[Chord]:
    """The section's chords in order, from bars if it has them."""
    symbols = (
        [bc.symbol for bar in section.bars for bc in bar.content.chords]
        if section.bars else [c.symbol for c in section.chords]
    )
    chords: list[Chord] = []
    for sym in symbols:
        try:
            chords.append(parse_chord(sym))
        except ValueError:
            continue
    return chords


def _same_key(a: Key, b: Key) -> bool:
    return a.root == b.root and a.mode == b.mode


def analyze_section(section: SectionInput, key: Key) -> SectionAnalysis:
    """Analyze a single section with dual-path routing.

    Routes to bar-aware analysis if section.bars is present,
    otherwise uses legacy chord-based analysis. Section-wide findings that
    need the whole chord sequence (line clichés, cadences) are added after.
    """
    if _should_use_bar_analysis(section):
        result = _analyze_section_bars(section, key)
    else:
        result = _analyze_section_legacy(section, key)
    chords = [ca.chord for ca in result.chords]
    result.key = key
    result.line_cliches = detect_line_cliches(chords)
    result.cadences = detect_cadences(chords, key)
    _apply_key_areas(result, chords, key)
    quiet_loop_deceptives(result.chords)
    _mark_related_twos(result, key)
    return result


_RELATED_TWO_QUALITIES = (ChordQuality.MINOR7, ChordQuality.MINOR, ChordQuality.HALF_DIMINISHED)


def _mark_related_twos(result: SectionAnalysis, key: Key) -> None:
    """Name the ii that goes with a secondary dominant (its "related ii").

    Bbm7 Eb7 Abmaj7 in "Misty" (Eb) is a ii–V into IV: Bbm7 is ii7/IV, not a
    v7 borrowed from somewhere: an "applied" ii–V that briefly tonicizes the
    chord it leads to (https://en.wikipedia.org/wiki/Ii%E2%80%93V%E2%80%93I_progression).
    """
    chords = result.chords
    for i, ca in enumerate(chords):
        if ca.is_diatonic or ca.local_diatonic or ca.chord.quality not in _RELATED_TWO_QUALITIES:
            continue
        nxt = next((c for c in chords[i + 1:] if c.chord.symbol != ca.chord.symbol), None)
        if nxt is None or not nxt.secondary_dominant or nxt.chord.root != (ca.chord.root + 5) % 12:
            continue
        target = nxt.secondary_dominant.split("/", 1)[1]
        seven = "7" if ca.chord.quality == ChordQuality.MINOR7 else (
            "ø7" if ca.chord.quality == ChordQuality.HALF_DIMINISHED else "")
        two = f"ii{seven}/{target}"
        # It is part of the applied ii–V, not a borrowing.
        ca.interpretations = [it for it in ca.interpretations if it.type != "borrowed"]
        ca.interpretations.insert(0, AnalysisInterpretation(
            type="related_ii",
            detail=f"{two}: with {nxt.chord.symbol} it makes a ii–V into {target}",
            confidence=0.9,
        ))


def _apply_key_areas(result: SectionAnalysis, chords: list[Chord], key: Key) -> None:
    """Read a section that moves through keys chord by chord in each key.

    D7 → Gmaj7 inside a section in B is V7–I in G, not a chord borrowed from
    B minor; each chord in another key gets that key and its numeral there.
    """
    # Whole passages moved to another key first (a chorus moved up, a verse
    # sung a half step higher); then short stays reached by V7 or ii–V.
    areas = find_transposed_keys(chords, key) or find_key_segments(chords, key) \
        or find_key_areas(chords, key)
    if not areas:
        return
    result.key_areas = areas
    result.key_cycle = find_key_cycle(areas, chords)
    # Each arrival in another key is a cadence in that key.
    known = {c.position for c in result.cadences}
    seen = {c.detail for c in result.cadences}
    for area in areas:
        if area.arrival is None or area.approach not in ("ii–V–I", "V7–I") or area.arrival in known:
            continue
        if _same_key(area.key, key):
            continue
        dom, tonic = chords[area.arrival - 1], chords[area.arrival]
        numerals = "V7–I" if area.key.mode == "major" else "V7–i"
        detail = f"{dom.symbol} → {tonic.symbol}: {numerals} in {area.key.root_name}"
        if detail in seen:
            continue
        seen.add(detail)
        result.cadences.append(Cadence(
            type="authentic",
            detail=detail,
            position=area.arrival,
            numerals=numerals,
        ))
    result.cadences.sort(key=lambda c: c.position)
    for i, ca in enumerate(result.chords):
        area = local_key_for(i, areas)
        if area is None or _same_key(area.key, key):
            continue
        ca.local_key = area.key
        # A mediant "of the tonic" is measured from the section's key, which
        # this chord is not in.
        ca.interpretations = [
            it for it in ca.interpretations
            if not (it.type == "chromatic_mediant" and "of the tonic" in it.detail)
        ]
        ca.local_numeral = assign_roman_numeral(ca.chord, area.key)
        ca.harmonic_function = harmonic_function(ca.chord, area.key)
        ca.local_diatonic = is_diatonic(ca.chord, area.key)
        if ca.local_diatonic or ca.local_numeral.startswith("V"):
            # The local key explains the chord: drop readings against the
            # section's key that it makes wrong.
            ca.interpretations = [
                it for it in ca.interpretations
                if it.type not in ("borrowed", "secondary_dominant")
            ]
            ca.secondary_dominant = None
        role = {
            "ii–V–I": "ii–V–I", "V7–I": "V7–I", "ii–V": "ii–V", "V7": "V7",
        }.get(area.approach, "")
        detail = f"{ca.local_numeral} in {area.key.root_name} {'major' if area.key.mode == 'major' else 'minor'}"
        if role:
            detail += f" ({role})"
        ca.interpretations.insert(0, AnalysisInterpretation(
            type="key_area", detail=detail, confidence=0.95,
        ))


def _should_use_bar_analysis(section: SectionInput) -> bool:
    """Detect if section should use bar-aware analysis.

    Task 1.2.1: Detection Logic
    """
    # Prefer bars if present and non-empty
    if section.bars:
        return True
    # Fall back to legacy if only chords present
    return False


def _try_parse_chord(symbol: str) -> bool:
    """Try to parse a chord symbol, return True if successful."""
    try:
        parse_chord(symbol)
        return True
    except ValueError:
        return False


def _analyze_section_legacy(section: SectionInput, key: Key) -> SectionAnalysis:
    """Analyze section using legacy flat chord list.

    Task 1.2.2: Legacy Path Handler
    This preserves the original analyze_section logic for backward compatibility.
    """
    # Parse chords from legacy format
    chords: list[Chord] = []
    for chord_input in section.chords:
        try:
            chords.append(parse_chord(chord_input.symbol))
        except ValueError:
            continue

    if not chords:
        return SectionAnalysis(name=section.name, lines=section.lines)

    # Analyze each chord
    chord_analyses: list[ChordAnalysis] = []
    for i, chord in enumerate(chords):
        prev = chords[i - 1] if i > 0 else None
        next_c = chords[i + 1] if i < len(chords) - 1 else None
        moves_to = next((c for c in chords[i + 1:] if c.symbol != chord.symbol), None)

        analysis = _analyze_chord(chord, prev, next_c, key, moves_to)
        chord_analyses.append(analysis)

    # Bass line analysis
    bass_line = extract_bass_line(chords)
    chromatic_runs = detect_chromatic_runs(bass_line, min_length=2)

    # Pattern detection
    patterns = detect_patterns(chords)

    return SectionAnalysis(
        name=section.name,
        chords=chord_analyses,
        bass_line=bass_line,
        chromatic_runs=chromatic_runs,
        patterns=patterns,
        lines=section.lines,
    )


def _analyze_section_bars(section: SectionInput, key: Key) -> SectionAnalysis:
    """Analyze section using bar-aware approach.

    Task 1.2.3: Bar-Aware Path Handler
    Analyzes each bar individually with timing context.
    """
    if not section.bars:
        return SectionAnalysis(name=section.name)

    # First pass: extract all chords chronologically
    all_chords: list[Chord] = []
    for bar in section.bars:
        for bar_chord in bar.content.chords:
            try:
                chord = parse_chord(bar_chord.symbol)
                all_chords.append(chord)
            except ValueError:
                continue

    # Second pass: analyze each bar with full context
    bar_analyses: list[BarAnalysis] = []
    chord_index = 0  # Track position in all_chords

    for bar_index, bar in enumerate(section.bars):
        bar_analysis = _analyze_bar(bar, bar_index, key, all_chords, chord_index)
        bar_analyses.append(bar_analysis)
        # Advance chord_index by number of chords in this bar
        chord_index += len([c for c in bar.content.chords if _try_parse_chord(c.symbol)])

    # Bass line analysis across all chords
    bass_line = extract_bass_line(all_chords) if all_chords else []
    chromatic_runs = detect_chromatic_runs(bass_line, min_length=2)

    # Pattern detection across all chords
    patterns = detect_patterns(all_chords)

    # Collect all chord analyses for legacy compatibility
    all_chord_analyses: list[ChordAnalysis] = []
    for bar_analysis in bar_analyses:
        all_chord_analyses.extend(bar_analysis.chord_analyses)

    return SectionAnalysis(
        name=section.name,
        chords=all_chord_analyses,  # Maintain legacy field
        bass_line=bass_line,
        chromatic_runs=chromatic_runs,
        patterns=patterns,
        bars=bar_analyses,  # New bar-based field
    )


def _analyze_bar(bar: Bar, bar_index: int, key: Key, all_chords: list[Chord], chord_index: int) -> BarAnalysis:
    """Analyze a single bar with timing context.

    Task 1.2.4: Analyze Individual Bar
    Extracts chords, analyzes each one, detects harmonic rhythm and riffs.

    Args:
        bar: The bar to analyze
        bar_index: Index of this bar in the section
        key: The song key
        all_chords: All chords in the section (chronologically)
        chord_index: Starting index of this bar's chords in all_chords
    """
    # Parse chords from bar
    chords: list[Chord] = []
    for bar_chord in bar.content.chords:
        try:
            chord = parse_chord(bar_chord.symbol)
            chords.append(chord)
        except ValueError:
            continue

    # Analyze each chord with full section context
    chord_analyses: list[ChordAnalysis] = []
    for i, chord in enumerate(chords):
        global_idx = chord_index + i

        # Get prev/next from global context
        prev = all_chords[global_idx - 1] if global_idx > 0 else None
        next_c = all_chords[global_idx + 1] if global_idx < len(all_chords) - 1 else None
        moves_to = next((c for c in all_chords[global_idx + 1:] if c.symbol != chord.symbol), None)

        analysis = _analyze_chord(chord, prev, next_c, key, moves_to)
        chord_analyses.append(analysis)

    # Detect harmonic rhythm for this bar
    harmonic_rhythm = _detect_harmonic_rhythm(bar)

    # Check for riff content
    has_riff = len(bar.content.notes) > 0 or len(bar.content.tab) > 0
    riff_analysis = None
    if has_riff:
        if bar.content.label:
            riff_analysis = bar.content.label
        else:
            note_count = len(bar.content.notes) + len(bar.content.tab)
            riff_analysis = f"{note_count} notes"

    return BarAnalysis(
        bar_index=bar_index,
        chord_analyses=chord_analyses,
        harmonic_rhythm=harmonic_rhythm,
        has_riff=has_riff,
        riff_analysis=riff_analysis,
    )


def _detect_harmonic_rhythm(bar: Bar) -> str:
    """Classify harmonic rhythm within a bar.

    Task 1.2.5: Harmonic Rhythm Detection

    Returns:
        - "static": one chord for whole bar
        - "half-bar": chord changes at halfway point
        - "per-beat": chord changes every beat
        - "syncopated": chords on off-beats
    """
    chords = bar.content.chords
    if len(chords) == 0:
        return "static"
    if len(chords) == 1:
        return "static"

    # Check if any chord is on off-beat (subdivision > 0)
    if any(c.beat_position.subdivision > 0 for c in chords):
        return "syncopated"

    # Check for halfway change first (beat 3 in 4/4, beat 2 in 3/4, etc.)
    time_sig = bar.time_signature
    halfway = (time_sig[0] // 2) + 1
    if len(chords) == 2:
        # Two chords: check if second is at halfway point
        if chords[1].beat_position.beat == halfway:
            return "half-bar"

    # Check beat positions for per-beat changes
    beats = [c.beat_position.beat for c in chords]
    # Per-beat means chord on every beat (or most beats)
    if len(chords) >= time_sig[0]:  # At least one chord per beat
        return "per-beat"

    return "static"


def _is_minor_key_dominant(chord: Chord, key: Key) -> bool:
    return (
        key.mode == "natural_minor"
        and chord.root == (key.root + 7) % 12
        and chord.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
    )


def _analyze_chord(
    chord: Chord,
    prev: Chord | None,
    next_c: Chord | None,
    key: Key,
    moves_to: Chord | None = None,
) -> ChordAnalysis:
    """Analyze a single chord in context."""
    analysis = ChordAnalysis(chord=chord)

    # Roman numeral
    analysis.roman_numeral = assign_roman_numeral(chord, key)

    # Diatonic check. The major V (V7) of a minor key is its own dominant: the
    # raised 7th of harmonic minor, not a secondary dominant or a borrowing.
    minor_dominant = _is_minor_key_dominant(chord, key)
    analysis.is_diatonic = is_diatonic(chord, key) or minor_dominant
    if minor_dominant:
        analysis.interpretations.append(AnalysisInterpretation(
            type="dominant",
            detail="The key's dominant, with the raised 7th of harmonic minor",
            confidence=0.95,
        ))

    # If not diatonic, check which parallel scales it belongs to
    # (likeliest borrowing source first).
    if not analysis.is_diatonic:
        analysis.diatonic_in_scales = rank_source_modes(chord, key)

    # Bass motion from previous chord
    if prev is not None:
        interval = interval_semitones(prev.bass, chord.bass)
        analysis.bass_motion_from_previous = classify_bass_motion(interval)

    # Common tones
    if prev is not None:
        ct = common_tones(chord.pitch_set(), prev.pitch_set())
        analysis.common_tones_with_previous = sorted(ct)
    if next_c is not None:
        ct = common_tones(chord.pitch_set(), next_c.pitch_set())
        analysis.common_tones_with_next = sorted(ct)

    # Secondary dominant
    sec_dom = None if minor_dominant else detect_secondary_dominant(chord, moves_to, key)
    if sec_dom:
        analysis.secondary_dominant = sec_dom
        analysis.interpretations.append(AnalysisInterpretation(
            type="secondary_dominant",
            detail=sec_dom,
            confidence=0.90,
        ))

    # Tritone substitution: a dominant seventh a half step above where it goes
    # (Gb7 → F in "The Girl from Ipanema") stands in for the V7 a tritone away
    # (C7 → F); the two share their 3rd and 7th
    # (https://en.wikipedia.org/wiki/Tritone_substitution).
    tritone_sub = (
        not analysis.is_diatonic and sec_dom is None
        and chord.quality == ChordQuality.DOMINANT7
        and moves_to is not None and (chord.root - 1) % 12 == moves_to.root
    )
    if tritone_sub:
        spell = lambda p: note_name_in_key(p, key.scale_pitches, key.mode, key_root_name=key.root_name)
        target = spell(moves_to.root)
        analysis.interpretations.append(AnalysisInterpretation(
            type="tritone_substitution",
            detail=(
                f"Tritone substitute for {spell((chord.root + 6) % 12)}7: it slides down a half step "
                f"to {target} instead of {spell((chord.root + 6) % 12)}7 falling a fifth to {target}"
            ),
            confidence=0.85,
        ))

    # Backdoor dominant: bVII7 -> I, the dominant borrowed from the parallel
    # minor that reaches the tonic from a whole step below
    # (https://en.wikipedia.org/wiki/Backdoor_progression).
    if (
        not analysis.is_diatonic and sec_dom is None and not tritone_sub
        and is_backdoor_resolution(chord, moves_to)
    ):
        spell = lambda p: note_name_in_key(p, key.scale_pitches, key.mode, key_root_name=key.root_name)
        analysis.interpretations.append(AnalysisInterpretation(
            type="backdoor_dominant",
            detail=(
                f"Backdoor dominant: bVII7 of {spell(moves_to.root)}, resolving up a whole step "
                f"instead of {spell((moves_to.root + 7) % 12)}7 falling a fifth"
            ),
            confidence=0.85,
        ))

    # Borrowed chord
    if not analysis.is_diatonic and not tritone_sub:
        # Likeliest source mode first, with the alternatives at lower confidence.
        for rank, source in enumerate(detect_borrowed_chord(chord, key)):
            analysis.interpretations.append(AnalysisInterpretation(
                type="borrowed",
                detail=f"Borrowed from {key.root_name} {source}",
                confidence=source_confidence(rank),
            ))

    # Diminished analysis
    if chord.quality in (ChordQuality.DIMINISHED, ChordQuality.DIMINISHED7):
        dim_interps = analyze_diminished(chord, prev, next_c, key)
        analysis.interpretations.extend(dim_interps)

    # Augmented analysis
    if chord.quality == ChordQuality.AUGMENTED:
        aug_interps = analyze_augmented(chord, prev, next_c, key)
        analysis.interpretations.extend(aug_interps)

    # Deceptive resolution
    deceptive = detect_deceptive_resolution(chord, next_c, key)
    if deceptive:
        analysis.deceptive_resolution = deceptive

    # Chromatic mediant (of the chord before, or of the tonic)
    mediant = chromatic_mediant_interpretation(
        chord, prev if prev is not None and prev.symbol != chord.symbol else None,
        key, analysis.is_diatonic,
    )
    if mediant:
        analysis.interpretations.append(mediant)

    # Tonic / subdominant / dominant
    analysis.harmonic_function = (
        harmonic_function(chord, key, analysis.secondary_dominant)
        if not minor_dominant else "dominant"
    )

    return analysis
