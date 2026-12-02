#!/usr/bin/env bash
set -euo pipefail

# Flexible installer for test-safety-net across Antigravity, Claude Code, and universal .agents/ roots.
# Usage:
#   ./scripts/install.sh [--platform antigravity|claude|universal] [--target project|global] \
#                        [--skills csv] [--mode copy|symlink] [--dry-run] [DEST_REPO]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PLATFORM="antigravity"
TARGET="project"
SKILLS_CSV=""
MODE="copy"
DRY_RUN=0
DEST_REPO="."

while [[ $# -gt 0 ]]; do
  case "$1" in
    --platform) PLATFORM="$2"; shift 2 ;;
    --target)   TARGET="$2"; shift 2 ;;
    --skills)   SKILLS_CSV="$2"; shift 2 ;;
    --mode)     MODE="$2"; shift 2 ;;
    --dry-run)  DRY_RUN=1; shift ;;
    -h|--help)
      echo "Usage: $0 [--platform antigravity|claude|universal] [--target project|global] [--skills csv] [--mode copy|symlink] [--dry-run] [DEST_REPO]"
      exit 0 ;;
    *) DEST_REPO="$1"; shift ;;
  esac
done

exec_or_echo() {
  echo "[install] $*"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    "$@"
  fi
}

install_dir_or_link() {
  local src="$1"
  local dst="$2"
  exec_or_echo mkdir -p "$(dirname "${dst}")"
  if [[ "${MODE}" == "symlink" ]]; then
    exec_or_echo rm -rf "${dst}"
    exec_or_echo ln -s "${src}" "${dst}"
  else
    exec_or_echo rm -rf "${dst}"
    exec_or_echo cp -R "${src}" "${dst}"
  fi
}

# Selective single/subset skill installation mode
if [[ -n "${SKILLS_CSV}" ]]; then
  if [[ "${TARGET}" == "global" ]]; then
    BASE_SKILLS_DIR="${HOME}/.gemini/config/skills"
    [[ "${PLATFORM}" == "claude" ]] && BASE_SKILLS_DIR="${HOME}/.claude/skills"
  else
    BASE_SKILLS_DIR="${DEST_REPO}/.agents/skills"
    [[ "${PLATFORM}" == "claude" ]] && BASE_SKILLS_DIR="${DEST_REPO}/.claude/skills"
  fi
  IFS=',' read -r -a SKILL_LIST <<< "${SKILLS_CSV}"
  for s in "${SKILL_LIST[@]}"; do
    s="$(echo "${s}" | tr -d '[:space:]')"
    [[ -z "${s}" ]] && continue
    SRC_SKILL="${REPO_ROOT}/skills/${s}"
    if [[ ! -d "${SRC_SKILL}" ]]; then
      echo "Error: skill '${s}' not found under ${REPO_ROOT}/skills/" >&2
      exit 1
    fi
    install_dir_or_link "${SRC_SKILL}" "${BASE_SKILLS_DIR}/${s}"
  done
  echo "[install] Selected skills installed into ${BASE_SKILLS_DIR}."
  exit 0
fi

# Full plugin bundle installation
case "${PLATFORM}" in
  antigravity)
    if [[ "${TARGET}" == "global" ]]; then
      DEST_PLUGIN="${HOME}/.gemini/config/plugins/test-safety-net"
    else
      DEST_PLUGIN="${DEST_REPO}/.agents/plugins/test-safety-net"
    fi
    install_dir_or_link "${REPO_ROOT}" "${DEST_PLUGIN}"
    echo "[install] Antigravity plugin installed at ${DEST_PLUGIN}"
    ;;
  claude)
    if [[ "${TARGET}" == "global" ]]; then
      DEST_PLUGIN="${HOME}/.claude/plugins/test-safety-net"
    else
      DEST_PLUGIN="${DEST_REPO}/.claude/plugins/test-safety-net"
    fi
    install_dir_or_link "${REPO_ROOT}" "${DEST_PLUGIN}"
    echo "[install] Claude Code plugin installed at ${DEST_PLUGIN}"
    ;;
  universal)
    DEST_BASE="${DEST_REPO}/.agents"
    for skill_dir in "${REPO_ROOT}/skills"/*; do
      [[ -d "${skill_dir}" ]] || continue
      name="$(basename "${skill_dir}")"
      install_dir_or_link "${skill_dir}" "${DEST_BASE}/skills/${name}"
    done
    exec_or_echo mkdir -p "${DEST_BASE}/rules"
    exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_BASE}/rules/test-safety-net.md"
    echo "[install] Universal skills + rule installed into ${DEST_BASE}"
    ;;
  *)
    echo "Unsupported --platform: ${PLATFORM} (choose antigravity|claude|universal)" >&2
    exit 1 ;;
esac
