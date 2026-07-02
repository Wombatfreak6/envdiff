"""envdiff — Detect drift between .env files.

Public API
----------
>>> from envdiff import compare, parse, DiffResult

Examples:
    Compare two files::

        result = compare(".env", ".env.example")
        if not result.is_clean():
            print("Missing:", result.missing)

    Parse a raw string::

        parsed = parse("KEY=value\\nSECRET=\\n# comment")
        print(parsed.entries["KEY"].value)    # "value"
        print(parsed.entries["SECRET"].value) # ""
"""
from __future__ import annotations

from envdiff.differ import compare, from_live_env
from envdiff.models import DiffResult, EnvEntry, ParseResult
from envdiff.parser import parse

__version__ = "0.1.0"

__all__ = [
    "compare",
    "from_live_env",
    "parse",
    "DiffResult",
    "EnvEntry",
    "ParseResult",
]
