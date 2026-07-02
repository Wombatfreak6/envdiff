"""conftest.py — Shared pytest fixtures for the envdiff test suite."""
from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Callable

import pytest


@pytest.fixture
def basic_env_str() -> str:
    """Standard .env content exercising a variety of assignment formats."""
    return textwrap.dedent(
        """\
        APP_NAME=myapp
        DEBUG=true
        DATABASE_URL="postgres://localhost/db"
        SECRET_KEY='s3cr3t key with spaces'
        PORT=3000
        EMPTY_VAR=
        WHITESPACE_VAR=   
        export EXPORTED=yes
        INLINE_COMMENT=value # this is a comment
        # Full-line comment — should be ignored
        HASH_IN_QUOTES="val # notcomment"

        UNICODE=héllo
        """
    )


@pytest.fixture
def basic_env_dict() -> dict[str, str]:
    """Equivalent plain dict for testing dict-input code paths."""
    return {
        "APP_NAME": "myapp",
        "DEBUG": "true",
        "DATABASE_URL": "postgres://localhost/db",
        "SECRET_KEY": "s3cr3t key with spaces",
        "PORT": "3000",
        "EMPTY_VAR": "",
        "WHITESPACE_VAR": "",
        "EXPORTED": "yes",
        "INLINE_COMMENT": "value",
        "HASH_IN_QUOTES": "val # notcomment",
        "UNICODE": "héllo",
    }


@pytest.fixture
def example_env_str() -> str:
    """.env.example content — canonical reference with documented keys."""
    return textwrap.dedent(
        """\
        # Application settings
        APP_NAME=
        DEBUG=
        DATABASE_URL=
        SECRET_KEY=
        PORT=
        # The following are optional
        OPTIONAL_KEY=
        """
    )


@pytest.fixture
def edge_case_env_str() -> str:
    """Content including BOM, CRLF, export prefix, inline comments, multiline."""
    return (
        "\ufeff"
        "export BOM_AND_EXPORT=ok\r\n"
        "CRLF_LINE=windows\r\n"
        'MULTILINE="line1\\nline2"\r\n'
        'ESCAPED_QUOTE="it\\"s fine"\r\n'
        "VARIABLE_REF=$OTHER_VAR\r\n"
    )


@pytest.fixture
def tmp_env_file(tmp_path: Path) -> Callable[[str], Path]:
    """Factory fixture: call with a string, receive a temporary .env Path."""

    def _factory(content: str, filename: str = ".env") -> Path:
        p = tmp_path / filename
        p.write_text(content, encoding="utf-8")
        return p

    return _factory
