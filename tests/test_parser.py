"""test_parser.py — Unit tests for envdiff.parser."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import pytest

from envdiff import parse
from envdiff.models import ParseResult


def test_basic_key_value() -> None:
    """KEY=value produces the correct key and unquoted value."""
    result = parse("KEY=value")
    assert result.entries["KEY"].value == "value"


def test_double_quoted_value() -> None:
    """Double-quoted values have the surrounding quotes stripped."""
    result = parse('KEY="hello world"')
    assert result.entries["KEY"].value == "hello world"


def test_single_quoted_value() -> None:
    """Single-quoted values have the surrounding quotes stripped."""
    result = parse("KEY='hello world'")
    assert result.entries["KEY"].value == "hello world"


def test_empty_value_gives_empty_string() -> None:
    """KEY= (nothing after equals) must produce value='' not None."""
    result = parse("KEY=")
    assert result.entries["KEY"].value == ""


def test_whitespace_only_value_stripped_to_empty() -> None:
    """Whitespace-only unquoted values are stripped to an empty string."""
    result = parse("KEY=   ")
    assert result.entries["KEY"].value == ""


def test_missing_equals_gives_none_value() -> None:
    """A bare key with no '=' must produce value=None."""
    result = parse("KEY")
    assert result.entries["KEY"].value is None


def test_export_prefix_stripped() -> None:
    """Lines beginning with 'export' are parsed normally after stripping."""
    result = parse("export KEY=value")
    assert result.entries["KEY"].value == "value"


def test_inline_comment_stripped() -> None:
    """Trailing '# comment' (preceded by whitespace) is removed from value."""
    result = parse("KEY=value # this is a comment")
    assert result.entries["KEY"].value == "value"


def test_hash_inside_quotes_not_stripped() -> None:
    """A '#' inside double quotes is part of the value, not a comment."""
    result = parse('KEY="val # notcomment"')
    assert result.entries["KEY"].value == "val # notcomment"


def test_hash_inside_single_quotes_not_stripped() -> None:
    """A '#' inside single quotes is part of the value, not a comment."""
    result = parse("KEY='val # notcomment'")
    assert result.entries["KEY"].value == "val # notcomment"


def test_full_line_comment_skipped() -> None:
    """Lines starting with '#' produce no entries."""
    result = parse("# This is a comment\nKEY=value")
    assert "# This is a comment" not in result.entries
    assert result.entries["KEY"].value == "value"


def test_blank_lines_skipped() -> None:
    """Blank and whitespace-only lines produce no entries."""
    result = parse("\n   \nKEY=value\n\n")
    assert len(result.entries) == 1
    assert "KEY" in result.entries


def test_bom_stripped() -> None:
    """A leading UTF-8 BOM (\\ufeff) is silently removed before parsing."""
    result = parse("\ufeffKEY=value")
    assert "KEY" in result.entries
    assert result.entries["KEY"].value == "value"


def test_crlf_normalised() -> None:
    """Windows CRLF line endings are normalised to LF before parsing."""
    result = parse("KEY=value\r\nOTHER=two")
    assert result.entries["KEY"].value == "value"
    assert result.entries["OTHER"].value == "two"


def test_duplicate_key_last_wins() -> None:
    """When a key appears twice, the last definition takes precedence."""
    result = parse("KEY=first\nKEY=second")
    assert result.entries["KEY"].value == "second"


def test_unicode_value_preserved() -> None:
    """Non-ASCII characters in values are stored without modification."""
    result = parse("KEY=héllo")
    assert result.entries["KEY"].value == "héllo"


def test_multiline_value_in_double_quotes() -> None:
    """A \\\\n escape sequence inside double quotes becomes a literal newline."""
    result = parse('KEY="line1\\nline2"')
    assert result.entries["KEY"].value == "line1\nline2"


def test_escaped_double_quote_inside_double_quoted_value() -> None:
    """A backslash-escaped double-quote inside a double-quoted value is unescaped."""
    result = parse(r'KEY="it\"s fine"')
    assert result.entries["KEY"].value == 'it"s fine'


def test_variable_reference_stored_raw() -> None:
    """Variable references like $OTHER are stored as-is, never expanded."""
    result = parse("KEY=$OTHER")
    assert result.entries["KEY"].value == "$OTHER"


def test_parse_from_path(tmp_env_file: Callable[[str], Path]) -> None:
    """parse() reads a real file when given an existing Path."""
    env_file = tmp_env_file("FROM_FILE=yes\n")
    result = parse(env_file)
    assert result.entries["FROM_FILE"].value == "yes"


def test_parse_from_string() -> None:
    """parse() treats a non-existent path string as raw .env content."""
    result = parse("FROM_STRING=yes")
    assert result.entries["FROM_STRING"].value == "yes"


def test_parse_returns_parse_result_type() -> None:
    """parse() always returns a ParseResult instance."""
    result = parse("KEY=val")
    assert isinstance(result, ParseResult)


def test_parse_warnings_populated_for_unknown_format() -> None:
    """Lines that cannot be parsed emit a warning instead of raising."""
    result = parse("THIS IS NOT VALID!!!")
    assert len(result.warnings) >= 1
    assert result.entries == {}


def test_parse_never_raises_on_garbage_input() -> None:
    """parse() must return a ParseResult even for completely garbage input."""
    result = parse("!@#$%^&*()_+\n\x00\x01\xff")
    assert isinstance(result, ParseResult)


def test_line_numbers_are_correct() -> None:
    """EnvEntry.line_number must reflect the 1-based line index in the source."""
    src = "FIRST=1\n# skip me\nSECOND=2"
    result = parse(src)
    assert result.entries["FIRST"].line_number == 1
    assert result.entries["SECOND"].line_number == 3


def test_raw_line_preserved() -> None:
    """EnvEntry.raw_line must contain the original unparsed line text."""
    result = parse('KEY="hello world" # a comment')
    entry = result.entries["KEY"]
    assert "KEY" in entry.raw_line
