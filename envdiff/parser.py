"""parser.py — .env file parser for envdiff.

Design goals
------------
* **No third-party dependencies** — only stdlib (``re``, ``pathlib``).
* **Never raises** on malformed input — always returns a :class:`ParseResult`
  with any problems surfaced in ``warnings``.
* **Last-value-wins** for duplicate keys (matches real-world shell semantics).
* Handles every edge case documented in §3 of the session prompt.
"""
from __future__ import annotations

import re
from pathlib import Path

from envdiff.models import EnvEntry, ParseResult

# ---------------------------------------------------------------------------
# Module-level compiled patterns
# ---------------------------------------------------------------------------

# Matches an optional leading "export " prefix (shell-style).
_EXPORT_RE = re.compile(r"^\s*export\s+")

# Splits a line into key and the rest (everything after the first '=').
_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)")

# A bare key with no '=' at all (e.g. just "MY_KEY").
_BARE_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)$")

# Strips a trailing unquoted inline comment ("  # some comment").
# Requires at least one whitespace before '#' to preserve URLs.
_INLINE_COMMENT_RE = re.compile(r"\s+#.*$")


def _strip_inline_comment(value: str) -> str:
    """Remove a trailing ``# comment`` from an *unquoted* value."""
    return _INLINE_COMMENT_RE.sub("", value)


def _find_closing_quote(s: str, quote_char: str) -> int:
    """Return the index of the first unescaped *quote_char* in *s*.

    Scans character by character to handle backslash escapes correctly.
    Returns ``-1`` when no unescaped closing quote is found.
    """
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and quote_char == '"':
            # Skip the escaped character.
            i += 2
            continue
        if ch == quote_char:
            return i
        i += 1
    return -1


def _parse_value(raw_value: str) -> str | None:
    """Parse the right-hand side of a ``KEY=<raw_value>`` assignment.

    Handles double-quoted (with escaping), single-quoted, and unquoted values.
    Returns ``""`` for explicitly empty assignments.
    """
    if raw_value == "":
        # KEY= with nothing after the equals sign.
        return ""

    # --- Double-quoted -------------------------------------------------------
    if raw_value.startswith('"'):
        inner = raw_value[1:]
        end = _find_closing_quote(inner, '"')
        if end != -1:
            quoted_content = inner[:end]
            # Unescape \" and expand \n, \t escape sequences.
            value = quoted_content.replace('\\"', '"').replace("\\'", "'")
            value = value.replace("\\n", "\n").replace("\\t", "\t")
            return value
        # Malformed — no closing quote; fall through to unquoted.

    # --- Single-quoted -------------------------------------------------------
    if raw_value.startswith("'"):
        inner = raw_value[1:]
        end = _find_closing_quote(inner, "'")
        if end != -1:
            # Single-quoted: no escape processing whatsoever.
            return inner[:end]
        # Malformed — fall through.

    # --- Unquoted ------------------------------------------------------------
    value = _strip_inline_comment(raw_value)
    return value.strip()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def parse(source: str | Path, *, encoding: str = "utf-8") -> ParseResult:
    """Parse a ``.env`` source into a mapping of variable names to entries.

    Args:
        source: Either a filesystem path (``str`` or :class:`~pathlib.Path`)
            pointing to an existing ``.env`` file, *or* a raw string
            containing the contents of a ``.env`` file.  Detection is done by
            checking whether the value resolves to an existing path on disk.
        encoding: Character encoding used when reading from a file.
            Defaults to ``"utf-8"``.

    Returns:
        A :class:`~envdiff.models.ParseResult` with the parsed entries and any
        diagnostic warnings.  This function **never raises** — malformed lines
        are skipped and recorded in ``ParseResult.warnings``.
    """
    entries: dict[str, EnvEntry] = {}
    parse_warnings: list[str] = []

    # ------------------------------------------------------------------
    # Resolve the source into a plain string
    # ------------------------------------------------------------------
    source_path: Path | None = None

    if isinstance(source, Path):
        source_path = source
    elif isinstance(source, str):
        candidate = Path(source)
        try:
            # OSError (ENAMETOOLONG) is raised on macOS/Linux when the string
            # is longer than the OS path limit (~1024 bytes).  In that case
            # the input is definitely raw content, not a file path.
            if candidate.exists() and candidate.is_file():
                source_path = candidate
        except OSError:
            pass  # treat as raw content string

    if source_path is not None:
        try:
            raw_bytes = source_path.read_bytes()
            # Strip UTF-8 BOM if present.
            if raw_bytes.startswith(b"\xef\xbb\xbf"):
                raw_bytes = raw_bytes[3:]
            source_text = raw_bytes.decode(encoding)
        except OSError as exc:
            parse_warnings.append(f"Could not read file {source_path}: {exc}")
            return ParseResult(entries={}, warnings=parse_warnings)
    else:
        source_text = str(source)
        # Strip BOM if present in the string itself.
        if source_text.startswith("\ufeff"):
            source_text = source_text[1:]

    # Normalise Windows CRLF → LF before splitting.
    source_text = source_text.replace("\r\n", "\n").replace("\r", "\n")

    # ------------------------------------------------------------------
    # Line-by-line parsing
    # ------------------------------------------------------------------
    for line_number, line in enumerate(source_text.split("\n"), start=1):
        raw_line = line
        stripped = line.strip()

        # Skip blank lines and full-line comments.
        if not stripped or stripped.startswith("#"):
            continue

        # Strip optional leading "export " prefix.
        export_stripped = _EXPORT_RE.sub("", stripped)

        # Try to match KEY=value assignment.
        assign_match = _ASSIGN_RE.match(export_stripped)
        if assign_match:
            key = assign_match.group(1)
            raw_value = assign_match.group(2)
            value = _parse_value(raw_value)
            # Last-value-wins: unconditionally overwrite any previous entry.
            entries[key] = EnvEntry(
                key=key,
                value=value,
                raw_line=raw_line,
                line_number=line_number,
            )
            continue

        # Try to match a bare key (no '=' at all).
        bare_match = _BARE_KEY_RE.match(export_stripped)
        if bare_match:
            key = bare_match.group(1)
            entries[key] = EnvEntry(
                key=key,
                value=None,
                raw_line=raw_line,
                line_number=line_number,
            )
            continue

        # Unrecognised line — record warning, never raise.
        parse_warnings.append(
            f"Line {line_number}: unrecognised format, skipped: {line!r}"
        )

    return ParseResult(entries=entries, warnings=parse_warnings)
