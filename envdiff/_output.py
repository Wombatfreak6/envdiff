"""_output.py — Rich terminal formatting helpers for envdiff.

All rendering logic lives here so that cli.py stays purely concerned
with argument parsing and exit-code decisions.  Tests that exercise
cli.py via CliRunner will capture this output on stdout.
"""
from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

if TYPE_CHECKING:
    from envdiff.models import DiffResult

# ---------------------------------------------------------------------------
# Colour tokens — reference these everywhere, never hardcode hex
# ---------------------------------------------------------------------------
SUCCESS = "green"
WARNING = "yellow"
ERROR = "bold red"
MUTED = "dim"
ACCENT = "cyan"


def _console() -> Console:
    """Return a fresh Console bound to the current sys.stdout.

    Creating Console() inside each call (rather than at module level) ensures
    that CliRunner's stdout replacement is honoured during tests — Rich stores
    the file reference at construction time.
    """
    return Console(highlight=False)


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def print_result(result: "DiffResult", *, json_mode: bool = False) -> None:
    """Dispatch to JSON or Rich table output.

    Args:
        result: The :class:`~envdiff.models.DiffResult` to render.
        json_mode: When ``True``, emit newline-terminated JSON parseable by
            ``jq`` instead of the Rich table.
    """
    if json_mode:
        _print_json(result)
    else:
        _print_table(result)


def _print_json(result: "DiffResult") -> None:
    """Serialise *result* to JSON and write it to stdout.

    Output shape::

        {
          "clean": true,
          "missing": [],
          "extra": [],
          "unset": [],
          "conflicts": {},
          "source": ".env",
          "reference": ".env.example"
        }

    ``conflicts`` values are objects ``{"source": "x", "reference": "y"}``
    so the output is self-documenting without needing positional knowledge.
    """
    data: dict[str, object] = {
        "clean": result.is_clean(),
        "missing": result.missing,
        "extra": result.extra,
        "unset": result.unset,
        "conflicts": {
            k: {"source": v[0], "reference": v[1]}
            for k, v in result.conflicts.items()
        },
        "source": result.source_path,
        "reference": result.reference_path,
    }
    # Use print() / sys.stdout directly so CliRunner captures the output
    # without any Rich encoding transformation.
    print(json.dumps(data, indent=2))


def _print_table(result: "DiffResult") -> None:
    """Render a Rich-formatted table summarising *result*.

    Layout
    ------
    * Clean → single green ✓ line.
    * Issues present → titled Panel containing a KEY | STATUS | DETAIL table,
      followed by a bold footer with the total issue count.
    """
    con = _console()

    if result.is_clean():
        con.print(f"[{SUCCESS}]✓ All clear — no drift detected.[/{SUCCESS}]")
        return

    table = Table(
        show_header=True,
        header_style=f"bold {ACCENT}",
        show_lines=False,
        box=None,
        padding=(0, 1),
    )
    table.add_column("KEY", style="bold", no_wrap=True)
    table.add_column("STATUS", no_wrap=True)
    table.add_column("DETAIL")

    for key in result.missing:
        table.add_row(key, f"[red]MISSING[/red]", "")

    for key in result.extra:
        table.add_row(key, f"[{WARNING}]EXTRA[/{WARNING}]", "")

    for key in result.unset:
        table.add_row(key, f"[dim yellow]UNSET[/dim yellow]", "")

    for key, (src_val, ref_val) in result.conflicts.items():
        detail = f"source={src_val!r}  ref={ref_val!r}"
        table.add_row(key, f"[{ERROR}]CONFLICT[/{ERROR}]", detail)

    total = (
        len(result.missing)
        + len(result.extra)
        + len(result.unset)
        + len(result.conflicts)
    )

    con.print(
        Panel(table, title="[bold]envdiff report[/bold]", border_style=ACCENT)
    )
    con.print(f"[bold]{total} issue(s) found[/bold]")


def print_parse_warnings(warnings: list[str]) -> None:
    """Print parser warnings as a dim-yellow list, only when warnings exist.

    Args:
        warnings: The ``ParseResult.warnings`` list from the parser.
    """
    if not warnings:
        return
    con = _console()
    for w in warnings:
        con.print(f"[{WARNING}]⚠  {w}[/{WARNING}]")
