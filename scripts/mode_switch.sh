#!/usr/bin/env bash
set -euo pipefail

# Human CLI helper to inspect or switch .safety-net/mode.
# Usage: ./scripts/mode_switch.sh [status|impl|strict|spec] [repo_dir]

ACTION="${1:-status}"
REPO_DIR="${2:-.}"
MODE_FILE="${REPO_DIR}/.safety-net/mode"

current_mode() {
  if [[ -f "${MODE_FILE}" ]]; then
    tr '[:upper:]' '[:lower:]' < "${MODE_FILE}" | tr -d '[:space:]'
  else
    echo "impl"
  fi
}

case "${ACTION}" in
  status)
    echo "repo: $(cd "${REPO_DIR}" && pwd)"
    echo "mode: $(current_mode) (default=impl -> force_ask on test edits)"
    ;;
  impl|strict|spec)
    mkdir -p "$(dirname "${MODE_FILE}")"
    printf '%s\n' "${ACTION}" > "${MODE_FILE}"
    echo "Switched ${MODE_FILE} -> ${ACTION}"
    case "${ACTION}" in
      impl)   echo "Policy: src/ allowed; tests/, snapshots, CI, and guardrails require human approval (force_ask)." ;;
      strict) echo "Policy: src/ allowed; tests/, snapshots, CI, and guardrails are hard-blocked (deny)." ;;
      spec)   echo "Policy: tests/ allowed for Spec-Blind authoring; src/ edits require human approval (force_ask)." ;;
    esac
    ;;
  *)
    echo "Usage: $0 [status|impl|strict|spec] [repo_dir]" >&2
    exit 1
    ;;
esac
