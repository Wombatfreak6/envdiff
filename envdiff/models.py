"""models.py — Core data structures for envdiff.

All public dataclasses live here so that parser.py and differ.py can both
import from a single, dependency-free module without circular imports.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EnvEntry:
    """A single key-value pair parsed from a .env file.

    Attributes:
        key: The variable name, e.g. ``DATABASE_URL``.
        value: The variable value, or ``None`` when the key appears on its own
            line with no ``=`` sign (bare key).  An empty string means the key
            was present but explicitly set to nothing (``KEY=``).
        raw_line: The original, unmodified source line — useful for debugging
            and round-trip diagnostics.
        line_number: 1-based line index in the source file, or ``-1`` when the
            entry was synthesised from a plain dict rather than a file.
    """

    key: str
    value: str | None  # None = key exists but has no value (no '=' sign)
    raw_line: str
    line_number: int

    def __repr__(self) -> str:
        val_repr = repr(self.value) if self.value is not None else "None"
        return (
            f"EnvEntry(key={self.key!r}, value={val_repr}, "
            f"line_number={self.line_number})"
        )


@dataclass
class ParseResult:
    """The return value of :func:`envdiff.parser.parse`.

    Attributes:
        entries: Mapping from variable name to :class:`EnvEntry`.  When a key
            appears more than once in the source, the *last* definition wins.
        warnings: Human-readable messages for lines that could not be cleanly
            parsed.  The parser never raises; it always degrades gracefully.
    """

    entries: dict[str, EnvEntry]
    warnings: list[str] = field(default_factory=list)

    def __repr__(self) -> str:
        n = len(self.entries)
        w = len(self.warnings)
        return f"ParseResult(entries={n} keys, warnings={w})"


@dataclass
class DiffResult:
    """The primary return value of :func:`envdiff.differ.compare`.

    Attributes:
        missing: Keys present in *reference* but absent from *source*.
        extra: Keys present in *source* but absent from *reference*.
        unset: Keys present in *source* (and in *reference*) whose value is
            ``None`` or the empty string — i.e. declared but never set.
        conflicts: Populated only when ``check_conflicts=True`` is passed to
            :func:`compare`.  Maps each conflicting key to a
            ``(source_value, reference_value)`` tuple.
        source_path: File-system path of *source*, or ``None`` when a string
            or dict was supplied.
        reference_path: File-system path of *reference*, or ``None`` when a
            string or dict was supplied.
        strict_mode: Mirrors the ``strict`` flag passed to :func:`compare`.
            When ``True`` callers should treat :attr:`extra` as an error.
    """

    missing: list[str]
    extra: list[str]
    unset: list[str]
    conflicts: dict[str, tuple[str, str]]  # key → (source_val, ref_val)
    source_path: str | None
    reference_path: str | None
    strict_mode: bool = False

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def is_clean(self) -> bool:
        """Return ``True`` when there are no issues of any kind.

        In strict mode :attr:`extra` keys also count as issues.  In
        non-strict mode :attr:`extra` keys are ignored by this predicate
        (they are still exposed on the object for the caller to inspect).
        """
        has_issues = bool(self.missing or self.unset or self.conflicts)
        if self.strict_mode:
            has_issues = has_issues or bool(self.extra)
        return not has_issues

    def summary(self) -> str:
        """Return a single-line, human-readable status string.

        Example::

            "2 missing, 1 unset, 0 extra, 1 conflict"
        """
        parts = [
            f"{len(self.missing)} missing",
            f"{len(self.extra)} extra",
            f"{len(self.unset)} unset",
            f"{len(self.conflicts)} conflict{'s' if len(self.conflicts) != 1 else ''}",
        ]
        if self.is_clean():
            return "clean — no issues found"
        return ", ".join(parts)

    def __repr__(self) -> str:
        return (
            f"DiffResult("
            f"missing={self.missing!r}, "
            f"extra={self.extra!r}, "
            f"unset={self.unset!r}, "
            f"conflicts={self.conflicts!r}, "
            f"is_clean={self.is_clean()}"
            f")"
        )
