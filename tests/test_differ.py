"""test_differ.py — Unit tests for envdiff.differ."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import pytest

from envdiff import compare, from_live_env
from envdiff.models import DiffResult

_SOURCE = "APP=myapp\nPORT=3000\nEMPTY=\nNO_VALUE\nEXTRA_KEY=surprise"
_REFERENCE = "APP=myapp\nPORT=\nEMPTY=\nNO_VALUE\nREQUIRED_KEY="


def test_missing_keys_detected() -> None:
    """Keys in reference but absent from source appear in DiffResult.missing."""
    result = compare(_SOURCE, _REFERENCE)
    assert "REQUIRED_KEY" in result.missing


def test_missing_keys_not_in_source_keys() -> None:
    """Missing keys are genuinely absent from source — not just empty."""
    result = compare("APP=myapp", "APP=myapp\nMISSING=")
    assert "MISSING" in result.missing
    assert "APP" not in result.missing


def test_extra_keys_detected() -> None:
    """Keys in source but absent from reference appear in DiffResult.extra."""
    result = compare(_SOURCE, _REFERENCE)
    assert "EXTRA_KEY" in result.extra


def test_unset_keys_detected_empty_string() -> None:
    """Keys shared by both sides whose source value is '' appear in unset."""
    result = compare(_SOURCE, _REFERENCE)
    assert "EMPTY" in result.unset


def test_unset_keys_detected_none() -> None:
    """Keys shared by both sides whose source value is None appear in unset."""
    result = compare(_SOURCE, _REFERENCE)
    assert "NO_VALUE" in result.unset


def test_missing_keys_not_in_unset() -> None:
    """Keys that are missing from source must NOT also appear in unset."""
    result = compare(_SOURCE, _REFERENCE)
    for key in result.missing:
        assert key not in result.unset


def test_no_diff_on_identical_envs() -> None:
    """Comparing an env to itself yields empty missing, extra, unset, conflicts."""
    env = "KEY=val\nOTHER=thing"
    result = compare(env, env)
    assert result.missing == []
    assert result.extra == []
    assert result.conflicts == {}


def test_is_clean_true_when_no_issues() -> None:
    """is_clean() returns True when source exactly matches reference."""
    env = "KEY=val"
    result = compare(env, env)
    assert result.is_clean() is True


def test_is_clean_false_when_missing() -> None:
    """is_clean() returns False when there are missing keys."""
    result = compare("", "REQUIRED=value")
    assert result.is_clean() is False


def test_is_clean_false_when_unset() -> None:
    """is_clean() returns False when there are unset keys."""
    result = compare("KEY=", "KEY=")
    assert result.is_clean() is False


def test_is_clean_false_when_conflicts() -> None:
    """is_clean() returns False when conflicts exist (and check_conflicts=True)."""
    result = compare("KEY=a", "KEY=b", check_conflicts=True)
    assert result.is_clean() is False


def test_ignore_keys_excluded_from_diff() -> None:
    """Keys listed in ignore_keys do not appear in any diff bucket."""
    result = compare(
        "APP=myapp",
        "APP=myapp\nSECRET=s3cr3t",
        ignore_keys=["SECRET"],
    )
    assert "SECRET" not in result.missing
    assert "SECRET" not in result.extra
    assert "SECRET" not in result.unset
    assert "SECRET" not in result.conflicts


def test_ignore_keys_does_not_affect_other_keys() -> None:
    """Ignoring one key must not suppress detection of other missing keys."""
    result = compare(
        "APP=myapp",
        "APP=myapp\nSECRET=s3cr3t\nOTHER=thing",
        ignore_keys=["SECRET"],
    )
    assert "OTHER" in result.missing


def test_strict_mode_flag_set_on_result() -> None:
    """DiffResult.strict_mode mirrors the strict= parameter."""
    result = compare("APP=myapp\nEXTRA=yes", "APP=myapp", strict=True)
    assert result.strict_mode is True


def test_strict_mode_is_clean_false_when_extra_keys() -> None:
    """In strict mode is_clean() returns False when extra keys exist."""
    result = compare("APP=myapp\nEXTRA=yes", "APP=myapp", strict=True)
    assert result.is_clean() is False


def test_non_strict_is_clean_ignores_extra() -> None:
    """In non-strict mode is_clean() does not count extra keys as failures."""
    result = compare("APP=myapp\nEXTRA=yes", "APP=myapp", strict=False)
    assert result.is_clean() is True


def test_compare_with_dict_source() -> None:
    """compare() accepts a plain dict as the source argument."""
    result = compare({"KEY": "val"}, "KEY=val")
    assert result.is_clean() is True


def test_compare_with_dict_reference() -> None:
    """compare() accepts a plain dict as the reference argument."""
    result = compare("KEY=val", {"KEY": "val"})
    assert result.is_clean() is True


def test_compare_dict_to_dict() -> None:
    """compare() works when both source and reference are plain dicts."""
    result = compare({"A": "1", "B": ""}, {"A": "1", "B": ""})
    assert "A" not in result.missing
    assert "A" not in result.extra


def test_compare_path_to_path(tmp_env_file: Callable[[str], Path]) -> None:
    """compare() reads both files when given Path objects."""
    src_file = tmp_env_file("KEY=val\n", ".env")
    ref_file = tmp_env_file("KEY=\n", ".env.example")
    result = compare(src_file, ref_file)
    assert "KEY" not in result.missing
    assert "KEY" not in result.extra


def test_compare_string_to_string() -> None:
    """compare() parses raw strings when they don't resolve to existing files."""
    result = compare("KEY=val\nSECOND=two", "KEY=val\nSECOND=")
    assert "KEY" not in result.missing
    assert "SECOND" not in result.missing


def test_source_path_set_for_file_input(tmp_env_file: Callable[[str], Path]) -> None:
    """DiffResult.source_path is populated when source is a file path."""
    src = tmp_env_file("KEY=val\n")
    result = compare(src, "KEY=")
    assert result.source_path is not None


def test_source_path_none_for_dict_input() -> None:
    """DiffResult.source_path is None when source is a dict."""
    result = compare({"KEY": "val"}, {"KEY": ""})
    assert result.source_path is None


def test_conflicts_populated_when_flag_true() -> None:
    """Conflicts dict is non-empty when check_conflicts=True and values differ."""
    result = compare("KEY=source_val", "KEY=ref_val", check_conflicts=True)
    assert "KEY" in result.conflicts
    assert result.conflicts["KEY"] == ("source_val", "ref_val")


def test_conflicts_empty_when_flag_false() -> None:
    """Conflicts dict is always empty when check_conflicts=False (default)."""
    result = compare("KEY=source_val", "KEY=ref_val")
    assert result.conflicts == {}


def test_conflicts_not_triggered_for_matching_values() -> None:
    """Keys with identical values in both sides must not appear in conflicts."""
    result = compare("KEY=same", "KEY=same", check_conflicts=True)
    assert "KEY" not in result.conflicts


def test_from_live_env_uses_os_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    """from_live_env() sources from os.environ via monkeypatch."""
    monkeypatch.setenv("LIVE_KEY", "live_value")
    monkeypatch.setenv("ANOTHER_LIVE", "foo")
    result = from_live_env("LIVE_KEY=\nANOTHER_LIVE=")
    assert "LIVE_KEY" not in result.missing
    assert "ANOTHER_LIVE" not in result.missing


def test_from_live_env_detects_missing_in_live_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """from_live_env() flags reference keys absent from os.environ as missing."""
    monkeypatch.delenv("DEFINITELY_NOT_SET_12345", raising=False)
    result = from_live_env("DEFINITELY_NOT_SET_12345=")
    assert "DEFINITELY_NOT_SET_12345" in result.missing


def test_summary_string_is_non_empty() -> None:
    """DiffResult.summary() always returns a non-empty string."""
    result = compare("KEY=val", "KEY=val\nMISSING=")
    assert isinstance(result.summary(), str)
    assert len(result.summary()) > 0


def test_summary_clean_message_when_no_issues() -> None:
    """summary() contains 'clean' when the result has no issues."""
    env = "KEY=val"
    result = compare(env, env)
    assert "clean" in result.summary().lower()


def test_summary_non_clean_contains_counts() -> None:
    """summary() mentions 'missing' when issues exist."""
    result = compare("", "REQUIRED=")
    assert "missing" in result.summary().lower()


def test_diffresult_repr_is_human_readable() -> None:
    """repr(DiffResult) must contain key field names for easy debugging."""
    result = compare("KEY=val", "KEY=val\nMISSING=")
    r = repr(result)
    assert "missing" in r
    assert "extra" in r
