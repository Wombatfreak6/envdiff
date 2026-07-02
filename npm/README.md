# dotdrift npm wrapper

> `npx @wombatfreak6/dotdrift` — use the [dotdrift](https://github.com/Wombatfreak6/envdiff)
> Python CLI without installing it globally.

## Requirements

- **Node.js** ≥ 18
- **Python** ≥ 3.11 on your `$PATH`
- **dotdrift Python package** installed:

```bash
pip install dotdrift
```

## Usage

```bash
# One-off via npx (no install needed)
npx @wombatfreak6/dotdrift check .env .env.example

# Or install globally — installs the `dotdrift` command
npm install -g @wombatfreak6/dotdrift
dotdrift check .env .env.example
```

All arguments are forwarded verbatim to the Python CLI, so every feature
documented in the [main README](https://github.com/Wombatfreak6/envdiff)
works identically.

## How it works

`index.js` is a thin Node.js shim that:

1. Verifies `python3 --version` succeeds.
2. Verifies `python3 -m envdiff --help` succeeds (dotdrift package is installed).
3. Calls `python3 -m envdiff <your args>` via `spawnSync` with `stdio: "inherit"`.
4. Forwards the exit code so CI pipelines get the same behaviour as the native command.

## License

MIT — see the root [LICENSE](https://github.com/Wombatfreak6/envdiff/blob/main/LICENSE) file.
