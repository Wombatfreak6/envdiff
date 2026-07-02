"""differ.py — Diff engine for envdiff.

Compares two env sources (file path, raw string, or plain dict) and returns
a :class:`~envdiff.models.DiffResult` describing every discrepancy.
"""
from __future__ import annotations

import os
from pathlib import Path

from envdiff.models import DiffResult, EnvEntry
from envdiff.parser import parse

# Type alias for the three accepted input shapes.
_EnvSource = str | Path | dict[str, str]


def _resolve(
    source: _EnvSource,
) -> tuple[dict[str, EnvEntry], str | None]:
    """Normalise any accepted input type into a ``{key: EnvEntry}`` dict.

    Args:
        source: A file path, raw ``.env`` string, or plain ``dict[str, str]``.

    Returns:
        A 2-tuple of ``(entries_dict, path_string_or_None)``.
    """
    if isinstance(source, dict):
        entries: dict[str, EnvEntry] = {
            k: EnvEntry(key=k, value=v, raw_line="", line_number=-1)
            for k, v in source.items()
        }
        return entries, None

    parse_result = parse(source)
    path_str: str | None = None
    if isinstance(source, Path):
        path_str = str(source)
    elif isinstance(source, str):
        candidate = Path(source)
        try:
            if candidate.exists() and candidate.is_file():
                path_str = source
        except OSError:
            pass  # path too long — treat as raw content, not a file path
    return parse_result.entries, path_str


def compare(
    source: _EnvSource,
    reference: _EnvSource,
    *,
    strict: bool = False,
    ignore_keys: list[str] | None = None,
    check_conflicts: bool = False,
) -> DiffResult:
    """Compare *source* against *reference* and return a :class:`DiffResult`.

    Args:
        source: The environment you are checking — a local ``.env`` file path,
            a raw ``.env`` string, or a plain ``dict[str, str]``.
        reference: The canonical source of truth — a ``.env.example`` path,
            a raw string, or a dict.
        strict: When ``True``, :attr:`DiffResult.is_clean` also treats *extra*
            keys as errors.
        ignore_keys: Optional list of key names to exclude from all
            comparisons.
        check_conflicts: When ``True``, populate :attr:`DiffResult.conflicts`
            for keys that exist in *both* but have different values.

    Returns:
        A :class:`~envdiff.models.DiffResult` describing every discrepancy.
    """
    _ignore: set[str] = set(ignore_keys) if ignore_keys else set()

    src_entries, src_path = _resolve(source)
    ref_entries, ref_path = _resolve(reference)

    src_keys = {k for k in src_entries if k not in _ignore}
    ref_keys = {k for k in ref_entries if k not in _ignore}

    missing = sorted(ref_keys - src_keys)
    extra = sorted(src_keys - ref_keys)

    shared_keys = src_keys & ref_keys
    unset = sorted(
        k
        for k in shared_keys
        if src_entries[k].value is None or src_entries[k].value == ""
    )

    conflicts: dict[str, tuple[str, str]] = {}
    if check_conflicts:
        for k in shared_keys:
            src_val = src_entries[k].value
            ref_val = ref_entries[k].value
            if src_val is not None and ref_val is not None and src_val != ref_val:
                conflicts[k] = (src_val, ref_val)

    return DiffResult(
        missing=missing,
        extra=extra,
        unset=unset,
        conflicts=conflicts,
        source_path=src_path,
        reference_path=ref_path,
        strict_mode=strict,
    )


def from_live_env(
    reference: _EnvSource,
    *,
    ignore_keys: list[str] | None = None,
) -> DiffResult:
    """Compare the live process environment against a reference.

    Wraps :func:`compare` with ``source=dict(os.environ)``.

    Args:
        reference: The canonical source of truth — a path, raw string, or dict.
        ignore_keys: Keys to exclude from all comparisons.

    Returns:
        A :class:`~envdiff.models.DiffResult` describing every discrepancy.
    """
    return compare(dict(os.environ), reference, ignore_keys=ignore_keys)
