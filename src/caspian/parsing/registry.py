"""Parser registry for multi-format detection and routing.

Phase 3.2: Multi-Format Parser Registry
Detects input format and routes to the appropriate parser.

Supported formats:
- format_a: Native Caspian format with metadata and sections
- website_paste: Plain text paste from website (chord/lyrics alternating)
- ug_html: Ultimate Guitar HTML paste
- tab4u_html: Tab4u HTML paste
- chordpro: ChordPro format (.cho, .chopro, .crd)
- bar_notation: Bar line notation (| chord | chord |)
"""

from __future__ import annotations

from enum import Enum
from typing import Protocol

from caspian.models.input import SongInput


class InputFormat(str, Enum):
    """Supported input format types."""
    FORMAT_A = "format_a"
    WEBSITE_PASTE = "website_paste"
    UG_HTML = "ug_html"
    TAB4U_HTML = "tab4u_html"
    CHORDPRO = "chordpro"
    BAR_NOTATION = "bar_notation"
    UNKNOWN = "unknown"


class FormatDetector:
    """Detects input format from raw text using heuristics."""

    @staticmethod
    def detect(text: str) -> InputFormat:
        """Detect the input format from raw text.

        Detection priority (checked in order):
        1. UG HTML - strongest indicators
        2. Tab4u HTML - unique Hebrew site markers
        3. ChordPro - distinctive directive syntax
        4. Format A - explicit metadata/structure
        5. Bar notation - pipe-delimited chord patterns
        6. Website paste - fallback for alternating chord/lyrics
        7. Unknown - if no patterns match

        Args:
            text: Raw input text to analyze

        Returns:
            Detected InputFormat enum value
        """
        if not text or not text.strip():
            return InputFormat.UNKNOWN

        stripped = text.strip()

        # 1. Check for Ultimate Guitar HTML
        if FormatDetector._is_ug_html(stripped):
            return InputFormat.UG_HTML

        # 2. Check for Tab4u HTML
        if FormatDetector._is_tab4u_html(stripped):
            return InputFormat.TAB4U_HTML

        # 3. Check for ChordPro format
        if FormatDetector._is_chordpro(stripped):
            return InputFormat.CHORDPRO

        # 4. Check for Format A (explicit structure)
        if FormatDetector._is_format_a(stripped):
            return InputFormat.FORMAT_A

        # 5. Check for bar notation
        if FormatDetector._is_bar_notation(stripped):
            return InputFormat.BAR_NOTATION

        # 6. Default to website paste if contains chords/lyrics
        if FormatDetector._looks_like_chord_sheet(stripped):
            return InputFormat.WEBSITE_PASTE

        return InputFormat.UNKNOWN

    @staticmethod
    def _is_ug_html(text: str) -> bool:
        """Check if text is Ultimate Guitar HTML paste."""
        ug_indicators = [
            '<div class="js-tab-content"',
            'data-content="chord"',
            'ultimate-guitar.com',
            'class="js-store"',
            '[/ch]',  # UG's chord markup: [ch]Am[/ch]
        ]
        return any(indicator in text for indicator in ug_indicators)

    @staticmethod
    def _is_tab4u_html(text: str) -> bool:
        """Check if text is Tab4u HTML paste."""
        tab4u_indicators = [
            'id="songContentTPL"',
            'class="song_words"',
            'tab4u.com',
            'class="chords"',
            'class="lyrics"',
        ]
        return any(indicator in text for indicator in tab4u_indicators)

    @staticmethod
    def _is_chordpro(text: str) -> bool:
        """Check if text uses ChordPro format.

        ChordPro uses curly-brace directives like {title:}, {key:}
        and square-bracket inline chords like [Am]lyrics.
        """
        import re

        # ChordPro directives with values: {title: ...}, {key: ...}, etc.
        directive_with_value_pattern = re.compile(
            r'\{(?:title|t|artist|a|key|tempo|time|capo|comment|c|st|subtitle|composer):',
            re.IGNORECASE
        )
        if directive_with_value_pattern.search(text):
            return True

        # ChordPro section markers (both short form and long form, with or without values)
        # {soc}, {eoc}, {start_of_chorus}, {start_of_verse: 2}, etc.
        section_marker_pattern = re.compile(
            r'\{(?:soc|eoc|sov|eov|sob|eob|sot|eot|'
            r'start_of_chorus|end_of_chorus|start_of_verse|end_of_verse|'
            r'start_of_bridge|end_of_bridge|start_of_tab|end_of_tab)(?:\s*:\s*.*)?\}',
            re.IGNORECASE
        )
        if section_marker_pattern.search(text):
            return True

        # Inline chord notation: [Am], [G7], [Dmaj7]
        # Must be paired with lyrics content (not just a bracket section header)
        inline_chord_pattern = re.compile(r'\[[A-G][#b]?[a-zA-Z0-9+/]*\]\w')
        if inline_chord_pattern.search(text):
            return True

        return False

    @staticmethod
    def _is_format_a(text: str) -> bool:
        """Check if text uses Format A (native Caspian format).

        Format A indicators:
        - Explicit metadata: "key: Am", "title: ...", "artist: ..."
        - Bracket section headers: [intro], [verse], [chorus]
        - Section header as first non-empty line (intro:, verse:)
        """
        import re

        lines = text.split('\n')

        # Check for explicit key metadata (strong signal)
        if re.search(r'^\s*key\s*:\s*[A-G]', text, re.IGNORECASE | re.MULTILINE):
            return True

        # Check for bracket section headers
        if re.search(r'^\s*\[[a-z]+\]\s*$', text, re.IGNORECASE | re.MULTILINE):
            return True

        # Check if first non-empty line is a section header
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            # Section header at start: "intro:", "verse:", etc.
            if re.match(r'^(intro|verse|chorus|bridge|outro|instrumental):', stripped, re.IGNORECASE):
                return True
            break

        return False

    @staticmethod
    def _is_bar_notation(text: str) -> bool:
        """Check if text uses bar notation (| chord | chord |).

        Bar notation has multiple lines with pipe-delimited chords.
        """
        import re

        # Pattern: | chord(s) | chord(s) |
        bar_pattern = re.compile(r'\|[\s\w#b/+\-]+\|')

        lines = text.split('\n')
        bar_line_count = 0

        for line in lines:
            stripped = line.strip()
            if bar_pattern.search(stripped):
                bar_line_count += 1

        # At least 2 lines with bar notation suggests this format
        if bar_line_count >= 2:
            return True

        # A paste that is only a bar line ("| C | A7 | Dm | G7 |"), maybe with
        # section names, is a bar chart too. Mixed with other text it is not.
        from caspian.parsing.bar_notation_parser import BarNotationParser
        parser = BarNotationParser()
        content = [ln.strip() for ln in lines if ln.strip()]
        bar_lines = [ln for ln in content if parser.is_pure_bar_line(ln)]
        others = [ln for ln in content if ln not in bar_lines
                  and not parser.SECTION_HEADER_PATTERN.match(ln)]
        return bool(bar_lines) and not others

    @staticmethod
    def _looks_like_chord_sheet(text: str) -> bool:
        """Check if text contains chord-like content (fallback heuristic).

        Returns True if text has multiple chord symbols that suggest
        it's a chord sheet of some kind.
        """
        import re

        # Count chord-like patterns
        chord_pattern = re.compile(r'\b[A-G][#b]?(?:m|maj|min|dim|aug|sus|add)?[0-9]?\b')
        matches = chord_pattern.findall(text)

        # At least 3 chord-like matches suggests a chord sheet
        return len(matches) >= 3


class ChordSheetParser(Protocol):
    """Protocol for chord sheet parsers.

    All parsers must implement a `parse` method that takes
    raw text and returns a validated SongInput model.
    """

    def parse(self, text: str) -> SongInput:
        """Parse raw text into a SongInput model.

        Args:
            text: Raw input text in the parser's format

        Returns:
            Validated SongInput model

        Raises:
            ValueError: If text cannot be parsed
        """
        ...


class ParserRegistry:
    """Central registry for format detection and parser routing."""

    def __init__(self) -> None:
        """Initialize empty registry."""
        self._parsers: dict[InputFormat, ChordSheetParser] = {}

    def register(self, format_type: InputFormat, parser: ChordSheetParser) -> None:
        """Register a parser for a specific format.

        Args:
            format_type: The format this parser handles
            parser: Parser instance implementing ChordSheetParser protocol
        """
        self._parsers[format_type] = parser

    def parse(self, text: str, format_hint: InputFormat | None = None) -> SongInput:
        """Parse text using auto-detection or explicit format hint.

        Args:
            text: Raw input text to parse
            format_hint: Optional explicit format (overrides auto-detection)

        Returns:
            Validated SongInput model

        Raises:
            ValueError: If format is unsupported or parsing fails
        """
        from caspian.parsing.paste_cleanup import clean_paste

        text = clean_paste(text)
        # Use explicit hint or auto-detect
        format_type = format_hint if format_hint else FormatDetector.detect(text)

        if format_type == InputFormat.UNKNOWN:
            raise ValueError("Could not detect input format. Please specify format explicitly.")

        if format_type not in self._parsers:
            raise ValueError(f"No parser registered for format: {format_type}")

        parser = self._parsers[format_type]
        try:
            song = parser.parse(text)
        except ValueError:
            song = None
        if song is not None and any(s.chords or s.bars for s in song.sections):
            return song
        # Nothing found, but the paste has bar lines mixed with other text
        # ("| Am | F | C | G |" under a title): read just the bar lines.
        bar_parser = self._parsers.get(InputFormat.BAR_NOTATION)
        if format_type != InputFormat.BAR_NOTATION and bar_parser is not None:
            from caspian.parsing.bar_notation_parser import BarNotationParser
            if any(BarNotationParser().is_pure_bar_line(ln) for ln in text.split("\n")):
                try:
                    bars = bar_parser.parse(text)
                    if any(s.bars for s in bars.sections):
                        return bars
                except ValueError:
                    pass
        if song is None:
            return parser.parse(text)  # raise the original error
        return song

    def get_parser(self, format_type: InputFormat) -> ChordSheetParser | None:
        """Get registered parser for a specific format.

        Args:
            format_type: The format type to look up

        Returns:
            Parser instance or None if not registered
        """
        return self._parsers.get(format_type)


# ---------------------------------------------------------------------------
# Parser Adapters
# ---------------------------------------------------------------------------

class FormatAParser:
    """Adapter for Format A parser."""

    def parse(self, text: str) -> SongInput:
        """Parse Format A text."""
        from caspian.parsing.chords_over_lyrics import looks_like_chords_over_lyrics, parse_chords_over_lyrics
        from caspian.parsing.input_parser import parse_format_a

        if looks_like_chords_over_lyrics(text):
            return parse_chords_over_lyrics(text)
        return parse_format_a(text)


def _parse_word_per_line(text: str) -> SongInput:
    """A sheet copied from Nagnu as plain text: one word or chord per line."""
    from caspian.parsing.chord_pro_parser import ChordProParser as Parser
    from caspian.parsing.word_per_line import word_per_line_to_inline

    return Parser().parse(word_per_line_to_inline(text))


class WebsitePasteParser:
    """Adapter for website paste parser."""

    def parse(self, text: str) -> SongInput:
        """Parse website paste text (with normalization)."""
        from caspian.parsing.chords_over_lyrics import looks_like_chords_over_lyrics, parse_chords_over_lyrics
        from caspian.parsing.input_parser import parse_format_a
        from caspian.parsing.website_normalizer import normalize_website_paste
        from caspian.parsing.fragment_lines import fragments_to_inline, looks_like_fragment_lines
        from caspian.parsing.hebrew_chord_rows import looks_like_hebrew_chord_rows, parse_hebrew_chord_rows
        from caspian.parsing.word_per_line import looks_like_word_per_line

        if looks_like_fragment_lines(text):
            from caspian.parsing.chord_pro_parser import ChordProParser as Parser

            return Parser().parse(fragments_to_inline(text))
        if looks_like_chords_over_lyrics(text):
            return parse_chords_over_lyrics(text)
        if looks_like_word_per_line(text):
            return _parse_word_per_line(text)
        if looks_like_hebrew_chord_rows(text):
            return parse_hebrew_chord_rows(text)

        from caspian.parsing.input_parser import _is_pure_chord_line

        rows = [ln for ln in text.split("\n") if ln.strip()]
        if rows and all(_is_pure_chord_line(ln) for ln in rows):
            return parse_format_a(text)  # chords alone (Chordify): keep its rows

        normalized = normalize_website_paste(text)
        return parse_format_a(normalized)


class UGHTMLParser:
    """Adapter for Ultimate Guitar HTML parser."""

    def parse(self, text: str) -> SongInput:
        """Parse Ultimate Guitar HTML."""
        # UG's own markup ("[ch]Am[/ch]" chords, "[tab]...[/tab]" blocks), e.g.
        # copied from the page source: only [ch] text is a chord, so read it with
        # the same reader as a searched UG song.
        if "[/ch]" in text:
            from caspian.sources.base import RawChordSheet
            from caspian.sources.converter import convert_raw_to_song_input
            from caspian.sources.ultimate_guitar import parse_ug_content

            sheet = RawChordSheet(title="", artist="", source_url="", raw_text=text,
                                  sections=parse_ug_content(text))
            return convert_raw_to_song_input(sheet)

        from caspian.parsing.input_parser import parse_format_a
        from caspian.parsing.website_normalizer import (
            parse_ultimate_guitar_html,
            normalize_website_paste,
        )

        # Extract text from HTML, then normalize
        extracted = parse_ultimate_guitar_html(text)
        normalized = normalize_website_paste(extracted)
        return parse_format_a(normalized)


class Tab4uHTMLParser:
    """Adapter for Tab4u HTML parser."""

    def parse(self, text: str) -> SongInput:
        """Parse Tab4u HTML."""
        from caspian.parsing.input_parser import parse_format_a
        from caspian.parsing.website_normalizer import (
            parse_tab4u_html,
            normalize_website_paste,
        )

        # Today's Tab4u song page (view source / saved page): read it with the
        # same reader as a searched Tab4u song, so both open the same.
        if "songContentTPL" in text:
            from caspian.sources.converter import convert_raw_to_song_input
            from caspian.sources.tab4u import parse_song_page

            return convert_raw_to_song_input(parse_song_page(text, "https://www.tab4u.com/"))

        # Old site markup (song_words / pre.chords): extract text, then normalize
        extracted = parse_tab4u_html(text)
        normalized = normalize_website_paste(extracted)
        return parse_format_a(normalized)


class BarNotationParser:
    """Adapter for bar notation parser."""

    def parse(self, text: str) -> SongInput:
        """Parse bar notation format."""
        from caspian.parsing.bar_notation_parser import BarNotationParser as Parser

        parser = Parser()
        return parser.parse(text)


class ChordProParser:
    """Adapter for ChordPro parser."""

    def parse(self, text: str) -> SongInput:
        """Parse ChordPro format."""
        from caspian.parsing.chord_pro_parser import ChordProParser as Parser

        parser = Parser()
        return parser.parse(text)


# ---------------------------------------------------------------------------
# Global Registry Initialization
# ---------------------------------------------------------------------------

_global_registry: ParserRegistry | None = None


def get_global_registry() -> ParserRegistry:
    """Get or create the global parser registry.

    Automatically registers all available parsers on first access.

    Returns:
        The global ParserRegistry singleton
    """
    global _global_registry
    if _global_registry is None:
        _global_registry = ParserRegistry()
        _register_default_parsers(_global_registry)
    return _global_registry


def _register_default_parsers(registry: ParserRegistry) -> None:
    """Register all default parsers in the registry.

    Args:
        registry: ParserRegistry to populate
    """
    # Format A (native Caspian format)
    registry.register(InputFormat.FORMAT_A, FormatAParser())

    # Website paste (plain text from websites)
    registry.register(InputFormat.WEBSITE_PASTE, WebsitePasteParser())

    # Ultimate Guitar HTML
    registry.register(InputFormat.UG_HTML, UGHTMLParser())

    # Tab4u HTML
    registry.register(InputFormat.TAB4U_HTML, Tab4uHTMLParser())

    # ChordPro format
    registry.register(InputFormat.CHORDPRO, ChordProParser())

    # Bar notation
    registry.register(InputFormat.BAR_NOTATION, BarNotationParser())
