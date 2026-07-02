"""cli.py — Typer CLI for envdiff.

Four commands
-------------
* ``check``  — compare two .env files
* ``sync``   — generate a redacted .env.example from a real .env
* ``live``   — compare os.environ against a reference file
* ``watch``  — poll a file for changes and re-run check on every save
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import typer

from envdiff._output import print_parse_warnings, print_result
from envdiff.differ import compare, from_live_env
from envdiff.parser import parse

app = typer.Typer(
    name="dotdrift",
    help="Detect drift between .env files.",
    add_completion=False,
    # Show subcommand docstrings in --help without truncation.
    no_args_is_help=True,
)

# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------


@app.command()
def check(
    source: Annotated[
        Path,
        typer.Argument(help="File to check (the env you own)."),
    ] = Path(".env"),
    reference: Annotated[
        Path,
        typer.Argument(help="Reference / source of truth."),
    ] = Path(".env.example"),
    strict: Annotated[
        bool,
        typer.Option("--strict", help="Exit 2 when extra keys exist."),
    ] = False,
    ignore: Annotated[
        list[str] | None,
        typer.Option("--ignore", help="Key to exclude (repeatable)."),
    ] = None,
    conflicts: Annotated[
        bool,
        typer.Option("--conflicts", help="Also check for value mismatches."),
    ] = False,
    json_mode: Annotated[
        bool,
        typer.Option("--json", help="Emit JSON output parseable by jq."),
    ] = False,
    quiet: Annotated[
        bool,
        typer.Option("--quiet", "-q", help="Suppress all output; only set exit code."),
    ] = False,
) -> None:
    """Compare SOURCE against REFERENCE and report drift.

    Exit codes:
      0 — clean
      1 — missing or unset keys found
      2 — strict mode and extra keys found
      3 — file not found or parse error
    """
    # --- Validate paths exist -----------------------------------------------
    if not source.exists():
        if not quiet:
            typer.echo(f"Error: source file not found: {source}", err=True)
        raise typer.Exit(3)
    if not reference.exists():
        if not quiet:
            typer.echo(f"Error: reference file not found: {reference}", err=True)
        raise typer.Exit(3)

    # --- Parse both files to surface warnings --------------------------------
    src_parsed = parse(source)
    ref_parsed = parse(reference)

    if not quiet:
        print_parse_warnings(src_parsed.warnings)
        print_parse_warnings(ref_parsed.warnings)

    # --- Diff ----------------------------------------------------------------
    result = compare(
        source,
        reference,
        strict=strict,
        ignore_keys=ignore or [],
        check_conflicts=conflicts,
    )

    if not quiet:
        print_result(result, json_mode=json_mode)

    # --- Exit code -----------------------------------------------------------
    # Strict-mode + extra keys takes priority (exit 2) so that callers using
    # --strict know the specific class of failure even when missing/unset also
    # exist.  The audit spec explicitly expects exit 2 whenever --strict fires.
    if result.strict_mode and result.extra:
        raise typer.Exit(2)
    if result.missing or result.unset or result.conflicts:
        raise typer.Exit(1)
    raise typer.Exit(0)


# ---------------------------------------------------------------------------
# sync
# ---------------------------------------------------------------------------


@app.command()
def sync(
    source: Annotated[
        Path,
        typer.Argument(help="Real .env file to read keys from."),
    ] = Path(".env"),
    output: Annotated[
        Path,
        typer.Option("--output", "-o", help="Path to write the generated file."),
    ] = Path(".env.example"),
    overwrite: Annotated[
        bool,
        typer.Option("--overwrite", help="Allow overwriting an existing file."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print output to stdout; write nothing."),
    ] = False,
) -> None:
    """Generate a redacted .env.example from SOURCE.

    Every value is replaced with an empty string so the file documents which
    keys exist without exposing real credentials.  A header comment block is
    prepended automatically.
    """
    if not source.exists():
        typer.echo(f"Error: source file not found: {source}", err=True)
        raise typer.Exit(3)

    if not dry_run and output.exists() and not overwrite:
        typer.echo(
            f"Error: {output} already exists. Use --overwrite to replace it.",
            err=True,
        )
        raise typer.Exit(1)

    parsed = parse(source)

    # Build header comment block.
    timestamp = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: list[str] = [
        "# Generated by envdiff sync",
        f"# Source: {source}",
        f"# Date: {timestamp}",
        "# Do not commit real values. Add your values to .env (gitignored).",
        "",
    ]

    # Write keys in source order (dict preserves insertion order; sort by
    # line_number as belt-and-suspenders for any edge cases).
    for _key, entry in sorted(
        parsed.entries.items(), key=lambda kv: kv[1].line_number
    ):
        lines.append(f"{entry.key}=")

    content = "\n".join(lines) + "\n"

    if dry_run:
        typer.echo(content, nl=False)
        return

    output.write_text(content, encoding="utf-8")
    typer.echo(f"Written: {output}")


# ---------------------------------------------------------------------------
# live
# ---------------------------------------------------------------------------


@app.command()
def live(
    reference: Annotated[
        Path,
        typer.Argument(help="Reference file to compare against."),
    ] = Path(".env.example"),
    ignore: Annotated[
        list[str] | None,
        typer.Option("--ignore", help="Key to exclude (repeatable)."),
    ] = None,
    json_mode: Annotated[
        bool,
        typer.Option("--json", help="Emit JSON output parseable by jq."),
    ] = False,
) -> None:
    """Compare the live process environment (os.environ) against REFERENCE."""
    if not reference.exists():
        typer.echo(f"Error: reference file not found: {reference}", err=True)
        raise typer.Exit(3)

    result = from_live_env(reference, ignore_keys=ignore or [])
    print_result(result, json_mode=json_mode)

    if result.missing or result.unset or result.conflicts:
        raise typer.Exit(1)
    raise typer.Exit(0)


# ---------------------------------------------------------------------------
# watch
# ---------------------------------------------------------------------------


@app.command()
def watch(
    source: Annotated[
        Path,
        typer.Argument(help="File to watch for changes."),
    ] = Path(".env"),
    reference: Annotated[
        Path,
        typer.Argument(help="Reference / source of truth."),
    ] = Path(".env.example"),
    interval: Annotated[
        float,
        typer.Option(help="Poll interval in seconds."),
    ] = 2.0,
    json_mode: Annotated[
        bool,
        typer.Option("--json", help="Emit JSON per check."),
    ] = False,
) -> None:
    """Watch SOURCE for changes and re-run check on every save."""
    if not source.exists():
        typer.echo(f"Error: source file not found: {source}", err=True)
        raise typer.Exit(3)
    if not reference.exists():
        typer.echo(f"Error: reference file not found: {reference}", err=True)
        raise typer.Exit(3)

    typer.echo(f"Watching {source} for changes. Ctrl+C to stop.")
    last_mtime = source.stat().st_mtime

    try:
        while True:
            time.sleep(interval)
            current_mtime = source.stat().st_mtime
            if current_mtime != last_mtime:
                last_mtime = current_mtime
                # Soft clear: separate runs with a visible divider.
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                typer.echo(f"\n{'─' * 60}")
                typer.echo(f"[{timestamp}] Change detected in {source}:")
                result = compare(source, reference)
                print_result(result, json_mode=json_mode)
    except KeyboardInterrupt:
        typer.echo("\nStopped.")
        raise typer.Exit(0)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """CLI entry point — called by the ``envdiff`` console script."""
    app()
