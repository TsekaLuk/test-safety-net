#!/usr/bin/env bash
set -euo pipefail

# Universal Git pre-commit safety-net fallback for ANY Agent Harness
# (Cline, Roo Code, Aider, Amp, Factory Droid, or local human commits).
# Blocks unauthorized test edits in `impl`/`strict` mode and runs static anti-cheat checks.

REPO_ROOT="$(git rev-parse --show-toplevel)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ANTI_CHEAT="${SAFETY_NET_ANTI_CHEAT:-${REPO_ROOT}/.agents/test-safety-net/scripts/check_anti_cheat.py}"

MODE="impl"
if [[ -f "${REPO_ROOT}/.safety-net/mode" ]]; then
  MODE="$(tr '[:upper:]' '[:lower:]' < "${REPO_ROOT}/.safety-net/mode" | tr -d '[:space:]')"
fi

if [[ "${MODE}" == "strict" ]]; then
  CHANGED_TESTS="$(git diff --cached --name-only | grep -iE '(^|/)(tests?|specs?|__tests__|golden_corpus)(/|$)|(_test|_spec)\.|(Test|Tests|Spec)\.[A-Za-z0-9_+]+$|\.(test|spec|snap|golden)$' || true)"
  if [[ -n "${CHANGED_TESTS}" ]]; then
    echo "[test-safety-net:strict] Blocked commit modifying protected test/snapshot files:" >&2
    echo "${CHANGED_TESTS}" >&2
    echo "Switch to spec mode via ./scripts/mode_switch.sh spec after human approval." >&2
    exit 1
  fi
fi

if [[ -f "${ANTI_CHEAT}" ]]; then
  python3 "${ANTI_CHEAT}" --repo "${REPO_ROOT}" --scan-only
fi
