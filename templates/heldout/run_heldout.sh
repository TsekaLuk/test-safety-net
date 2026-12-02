#!/usr/bin/env bash
set -euo pipefail

# Wrapper that executes an external held-out suite and redacts raw test inputs on failure.
# Usage: ./run_heldout.sh <heldout_dir>

HELDOUT_DIR="${1:?Usage: $0 <heldout_dir>}"
RUNNER="${HELDOUT_DIR}/run.sh"

if [[ ! -x "${RUNNER}" ]]; then
  echo "[heldout] Missing executable runner: ${RUNNER}" >&2
  exit 1
fi

LOG_FILE="$(mktemp)"
trap 'rm -f "${LOG_FILE}"' EXIT

if "${RUNNER}" >"${LOG_FILE}" 2>&1; then
  echo "[heldout] PASS: All external held-out scenarios satisfied."
  exit 0
else
  echo "[heldout] FAIL: One or more external held-out invariants failed."
  echo "[heldout] Sanitized rule summary (raw fixtures intentionally withheld from Agent):"
  grep -E "^(RULE_FAIL|INVARIANT_FAIL):" "${LOG_FILE}" || echo "  - Unlabeled held-out failure (inspect CI private logs)."
  exit 1
fi
