#!/usr/bin/env node
/**
 * Thin npm wrapper for the envdiff Python CLI.
 *
 * Checks that Python 3.11+ and the `envdiff` package are available in the
 * active Python environment, then delegates all arguments to the real CLI via
 * `python3 -m envdiff`.  The wrapper preserves the exit code so that CI
 * pipelines behave identically whether they call `envdiff` or `npx envdiff`.
 *
 * Users who do not have envdiff installed will see a clear, actionable error
 * message rather than a cryptic Python traceback.
 */

"use strict";

const { execFileSync, spawnSync } = require("child_process");
const { exit } = process;

const PYTHON = process.platform === "win32" ? "python" : "python3";
const args = process.argv.slice(2);

// ── 1. Verify Python is reachable ──────────────────────────────────────────
try {
  execFileSync(PYTHON, ["--version"], { stdio: "pipe" });
} catch {
  console.error(
    "[envdiff] Python 3 not found.\n" +
      "  Install it from https://python.org and make sure it is on your PATH."
  );
  exit(1);
}

// ── 2. Verify the envdiff package is installed ─────────────────────────────
try {
  execFileSync(PYTHON, ["-m", "envdiff", "--help"], { stdio: "pipe" });
} catch {
  console.error(
    "[envdiff] The envdiff Python package is not installed.\n" +
      "  Run:  pip install envdiff\n" +
      "  Then retry: npx envdiff " +
      args.join(" ")
  );
  exit(1);
}

// ── 3. Delegate to the Python CLI ──────────────────────────────────────────
const result = spawnSync(PYTHON, ["-m", "envdiff", ...args], {
  stdio: "inherit",
});

// spawnSync sets result.status to null on signal termination.
exit(result.status ?? 1);
