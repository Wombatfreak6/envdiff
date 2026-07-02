# Changelog

All notable changes to this project will be documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.1.0] — 2026-07-02

### Added

- **`dotdrift check`** — compare two `.env` files and report missing, extra,
  unset, and (optionally) conflicting keys.  Supports `--strict`, `--ignore`,
  `--conflicts`, `--json`, and `--quiet` flags.
- **`dotdrift sync`** — generate a redacted `.env.example` from a real `.env`.
  Supports `--output`, `--overwrite`, and `--dry-run`.
- **`dotdrift live`** — compare `os.environ` against a reference file using
  `from_live_env()`.
- **`dotdrift watch`** — poll a `.env` file for changes and re-run `check` on
  every save.  Uses `stat().st_mtime` with no external dependencies.
- **Python API**: `compare()`, `from_live_env()`, `parse()` — all importable
  from the top-level `envdiff` package (`from envdiff import compare`).
- **JSON output** (`--json`) for all commands, designed to pipe into `jq`.
- **Strict mode** (`--strict`) — exits 2 when undocumented extra keys exist.
- **Rich terminal output** — coloured tables with MISSING / EXTRA / UNSET /
  CONFLICT badges, wrapped in a named panel.
- **npm wrapper** — `npx dotdrift` delegates to `python3 -m envdiff` with
  friendly error messages when Python or the package is missing.
- **`pyproject.toml`** with Hatchling build backend, `dotdrift` console-script
  entry point, and `[dev]` optional dependencies.
- **GitHub Actions CI** — pytest matrix across Python 3.11 and 3.12.
- **GitHub Actions publish** — OIDC trusted-publisher flow triggered on
  `v*.*.*` git tags; no API key stored in repository secrets.
