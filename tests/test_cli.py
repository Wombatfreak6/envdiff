"""test_cli.py — Integration tests for the envdiff CLI.

Uses typer.testing.CliRunner — no subprocess, no hardcoded paths.
All file I/O is done through pytest's tmp_path fixture.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from envdiff.cli import app

runner = CliRunner()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# check — exit codes
# ---------------------------------------------------------------------------


def test_check_clean_env_exits_0(tmp_path: Path) -> None:
    """check exits 0 when source has all reference keys with non-empty values."""
    src = _write(tmp_path, ".env", "KEY=value\nPORT=3000\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nPORT=\n")
    result = runner.invoke(app, ["check", str(src), str(ref)])
    assert result.exit_code == 0


def test_check_missing_keys_exits_1(tmp_path: Path) -> None:
    """check exits 1 when source is missing a key that reference declares."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nMISSING_KEY=\n")
    result = runner.invoke(app, ["check", str(src), str(ref)])
    assert result.exit_code == 1


def test_check_extra_keys_strict_exits_2(tmp_path: Path) -> None:
    """check exits 2 in strict mode when source has undocumented extra keys."""
    src = _write(tmp_path, ".env", "KEY=value\nEXTRA=surprise\n")
    ref = _write(tmp_path, ".env.example", "KEY=\n")
    result = runner.invoke(app, ["check", str(src), str(ref), "--strict"])
    assert result.exit_code == 2


def test_check_extra_keys_no_strict_exits_0(tmp_path: Path) -> None:
    """check exits 0 (non-strict) when source has extra keys but nothing missing."""
    src = _write(tmp_path, ".env", "KEY=value\nEXTRA=surprise\n")
    ref = _write(tmp_path, ".env.example", "KEY=\n")
    result = runner.invoke(app, ["check", str(src), str(ref)])
    assert result.exit_code == 0


def test_check_file_not_found_exits_3(tmp_path: Path) -> None:
    """check exits 3 when the source file does not exist."""
    ref = _write(tmp_path, ".env.example", "KEY=\n")
    nonexistent = tmp_path / "does_not_exist.env"
    result = runner.invoke(app, ["check", str(nonexistent), str(ref)])
    assert result.exit_code == 3


def test_check_reference_not_found_exits_3(tmp_path: Path) -> None:
    """check exits 3 when the reference file does not exist."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    nonexistent = tmp_path / "does_not_exist.example"
    result = runner.invoke(app, ["check", str(src), str(nonexistent)])
    assert result.exit_code == 3


# ---------------------------------------------------------------------------
# check — JSON output
# ---------------------------------------------------------------------------


def test_check_json_output_is_valid_json(tmp_path: Path) -> None:
    """check --json produces output parseable by json.loads()."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nMISSING=\n")
    result = runner.invoke(app, ["check", str(src), str(ref), "--json"])
    # Should not raise.
    parsed = json.loads(result.output)
    assert isinstance(parsed, dict)


def test_check_json_contains_expected_keys(tmp_path: Path) -> None:
    """check --json output contains all required top-level keys."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nMISSING=\n")
    result = runner.invoke(app, ["check", str(src), str(ref), "--json"])
    data = json.loads(result.output)
    for key in ("clean", "missing", "extra", "unset", "conflicts", "source", "reference"):
        assert key in data, f"JSON output missing key: {key!r}"


def test_check_json_missing_key_in_array(tmp_path: Path) -> None:
    """check --json correctly lists the missing key in the 'missing' array."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nMISSING_KEY=\n")
    result = runner.invoke(app, ["check", str(src), str(ref), "--json"])
    data = json.loads(result.output)
    assert "MISSING_KEY" in data["missing"]


# ---------------------------------------------------------------------------
# check — --ignore
# ---------------------------------------------------------------------------


def test_check_ignore_option_excludes_key(tmp_path: Path) -> None:
    """--ignore KEY prevents that key from causing a non-zero exit."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    # Reference has IGNORED_KEY but source does not — normally exit 1.
    ref = _write(tmp_path, ".env.example", "KEY=\nIGNORED_KEY=\n")
    result = runner.invoke(
        app, ["check", str(src), str(ref), "--ignore", "IGNORED_KEY"]
    )
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# check — --quiet
# ---------------------------------------------------------------------------


def test_check_quiet_produces_no_output(tmp_path: Path) -> None:
    """--quiet suppresses all stdout/stderr output."""
    src = _write(tmp_path, ".env", "KEY=value\n")
    ref = _write(tmp_path, ".env.example", "KEY=\nMISSING=\n")
    result = runner.invoke(app, ["check", str(src), str(ref), "--quiet"])
    # Output should be empty (or only whitespace).
    assert result.output.strip() == ""


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------


def test_sync_creates_example_file(tmp_path: Path) -> None:
    """sync writes a new .env.example when the output path does not exist."""
    src = _write(tmp_path, ".env", "KEY=secret\nPORT=3000\n")
    output = tmp_path / ".env.example"
    runner.invoke(app, ["sync", str(src), "--output", str(output)])
    assert output.exists()


def test_sync_redacts_all_values(tmp_path: Path) -> None:
    """sync replaces every value with an empty string in the output file."""
    src = _write(tmp_path, ".env", "SECRET=supersecret\nPORT=3000\n")
    output = tmp_path / ".env.example"
    runner.invoke(app, ["sync", str(src), "--output", str(output)])
    content = output.read_text()
    # Non-comment, non-blank lines must all end with '=' and have no value.
    data_lines = [
        line for line in content.splitlines() if line and not line.startswith("#")
    ]
    for line in data_lines:
        assert "=" in line
        key, _, value = line.partition("=")
        assert value == "", f"Expected empty value for {key!r}, got {value!r}"


def test_sync_dry_run_prints_to_stdout(tmp_path: Path) -> None:
    """sync --dry-run writes to stdout and creates no file."""
    src = _write(tmp_path, ".env", "KEY=secret\n")
    output = tmp_path / ".env.example"
    result = runner.invoke(
        app, ["sync", str(src), "--output", str(output), "--dry-run"]
    )
    assert not output.exists(), "dry-run must not create a file"
    assert "KEY=" in result.output


def test_sync_no_overwrite_aborts(tmp_path: Path) -> None:
    """sync aborts with a non-zero exit when output exists and --overwrite is absent."""
    src = _write(tmp_path, ".env", "KEY=secret\n")
    output = _write(tmp_path, ".env.example", "# existing\n")
    result = runner.invoke(app, ["sync", str(src), "--output", str(output)])
    assert result.exit_code != 0


def test_sync_overwrite_flag_allows_write(tmp_path: Path) -> None:
    """sync --overwrite replaces an existing output file."""
    src = _write(tmp_path, ".env", "KEY=secret\n")
    output = _write(tmp_path, ".env.example", "# old content\n")
    result = runner.invoke(
        app, ["sync", str(src), "--output", str(output), "--overwrite"]
    )
    assert result.exit_code == 0
    assert "KEY=" in output.read_text()


def test_sync_header_comment_present(tmp_path: Path) -> None:
    """sync prepends the standard header comment block to the output."""
    src = _write(tmp_path, ".env", "KEY=secret\n")
    output = tmp_path / ".env.example"
    runner.invoke(app, ["sync", str(src), "--output", str(output)])
    content = output.read_text()
    assert "Generated by envdiff sync" in content
    assert "Do not commit real values" in content


# ---------------------------------------------------------------------------
# live
# ---------------------------------------------------------------------------


def test_live_command_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """live command succeeds when the reference file exists."""
    monkeypatch.setenv("LIVE_TEST_KEY_ENVDIFF", "hello")
    ref = _write(tmp_path, ".env.example", "LIVE_TEST_KEY_ENVDIFF=\n")
    result = runner.invoke(app, ["live", str(ref)])
    # The command should not crash (exit 0 or 1 depending on the real environ).
    assert result.exit_code in (0, 1)


def test_live_json_output_is_valid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """live --json emits parseable JSON."""
    monkeypatch.setenv("LIVE_TEST_KEY_ENVDIFF", "hello")
    ref = _write(tmp_path, ".env.example", "LIVE_TEST_KEY_ENVDIFF=\n")
    result = runner.invoke(app, ["live", str(ref), "--json"])
    data = json.loads(result.output)
    assert "missing" in data


# ---------------------------------------------------------------------------
# watch
# ---------------------------------------------------------------------------


def test_watch_exits_on_keyboard_interrupt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """watch handles KeyboardInterrupt cleanly and exits with code 0."""
    src = _write(tmp_path, ".env", "KEY=val\n")
    ref = _write(tmp_path, ".env.example", "KEY=\n")

    # Make time.sleep raise KeyboardInterrupt immediately so the loop exits.
    def _raise_interrupt(n: float) -> None:  # noqa: ARG001
        raise KeyboardInterrupt

    monkeypatch.setattr("envdiff.cli.time.sleep", _raise_interrupt)

    result = runner.invoke(app, ["watch", str(src), str(ref), "--interval", "1"])
    assert result.exit_code == 0
    assert "Stopped" in result.output


def test_watch_prints_watching_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """watch prints the 'Watching …' banner before entering the loop."""
    src = _write(tmp_path, ".env", "KEY=val\n")
    ref = _write(tmp_path, ".env.example", "KEY=\n")

    monkeypatch.setattr("envdiff.cli.time.sleep", lambda n: (_ for _ in ()).throw(KeyboardInterrupt()))

    result = runner.invoke(app, ["watch", str(src), str(ref)])
    assert "Watching" in result.output
