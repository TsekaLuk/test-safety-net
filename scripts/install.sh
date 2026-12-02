#!/usr/bin/env bash
set -euo pipefail

# Multi-Harness Installer for test-safety-net.
# Supports ALL mainstream AI Coding Agent Harnesses:
#   antigravity | claude | codex | grok-build (alias: cursor/grok) | gemini | copilot | windsurf | opencode | cline | roo | universal | all
# Accepts comma-separated platforms (e.g. `--platform antigravity,codex,grok-build,claude`).
#
# Usage:
#   ./scripts/install.sh [--platform LIST] [--target project|global] \
#                        [--skills csv] [--mode copy|symlink] [--dry-run] [DEST_REPO]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PLATFORMS_CSV="antigravity"
TARGET="project"
SKILLS_CSV=""
MODE="copy"
DRY_RUN=0
DEST_REPO="."

while [[ $# -gt 0 ]]; do
  case "$1" in
    --platform) PLATFORMS_CSV="$2"; shift 2 ;;
    --target)   TARGET="$2"; shift 2 ;;
    --skills)   SKILLS_CSV="$2"; shift 2 ;;
    --mode)     MODE="$2"; shift 2 ;;
    --dry-run)  DRY_RUN=1; shift ;;
    -h|--help)
      echo "Usage: $0 [--platform antigravity|claude|codex|grok-build|gemini|copilot|windsurf|opencode|cline|roo|universal|all] [--target project|global] [--skills csv] [--mode copy|symlink] [--dry-run] [DEST_REPO]"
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

install_skills_into() {
  local base_skills_dir="$1"
  if [[ -n "${SKILLS_CSV}" ]]; then
    IFS=',' read -r -a SKILL_LIST <<< "${SKILLS_CSV}"
    for s in "${SKILL_LIST[@]}"; do
      s="$(echo "${s}" | tr -d '[:space:]')"
      [[ -z "${s}" ]] && continue
      local src_skill="${REPO_ROOT}/skills/${s}"
      if [[ ! -d "${src_skill}" ]]; then
        echo "Error: skill '${s}' not found under ${REPO_ROOT}/skills/" >&2
        exit 1
      fi
      install_dir_or_link "${src_skill}" "${base_skills_dir}/${s}"
    done
  else
    for skill_dir in "${REPO_ROOT}/skills"/*; do
      [[ -d "${skill_dir}" ]] || continue
      install_dir_or_link "${skill_dir}" "${base_skills_dir}/$(basename "${skill_dir}")"
    done
  fi
}

write_hook_with_path() {
  local tpl="$1"
  local dst="$2"
  local from_prefix="$3"
  local to_prefix="$4"
  exec_or_echo mkdir -p "$(dirname "${dst}")"
  echo "[install] write hook ${dst} (from ${tpl})"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    python3 -c '
import pathlib, sys
src, dst, old, new = sys.argv[1:5]
text = pathlib.Path(src).read_text(encoding="utf-8")
pathlib.Path(dst).write_text(text.replace(old, new), encoding="utf-8")
' "${tpl}" "${dst}" "${from_prefix}" "${to_prefix}"
  fi
}

install_one_platform() {
  local platform="$1"
  case "${platform}" in
    antigravity)
      local dst="${DEST_REPO}/.agents/plugins/test-safety-net"
      [[ "${TARGET}" == "global" ]] && dst="${HOME}/.gemini/config/plugins/test-safety-net"
      if [[ -n "${SKILLS_CSV}" ]]; then
        local sdir="${DEST_REPO}/.agents/skills"
        [[ "${TARGET}" == "global" ]] && sdir="${HOME}/.gemini/config/skills"
        install_skills_into "${sdir}"
      else
        install_dir_or_link "${REPO_ROOT}" "${dst}"
      fi
      echo "[install:antigravity] Ready at ${dst}"
      ;;

    claude)
      local dst="${DEST_REPO}/.claude/plugins/test-safety-net"
      [[ "${TARGET}" == "global" ]] && dst="${HOME}/.claude/plugins/test-safety-net"
      if [[ -n "${SKILLS_CSV}" ]]; then
        local sdir="${DEST_REPO}/.claude/skills"
        [[ "${TARGET}" == "global" ]] && sdir="${HOME}/.claude/skills"
        install_skills_into "${sdir}"
      else
        install_dir_or_link "${REPO_ROOT}" "${dst}"
      fi
      echo "[install:claude] Ready at ${dst}"
      ;;

    codex)
      local root_dir="${DEST_REPO}/.codex"
      local script_ref=".codex/test-safety-net/scripts/guard_test_readonly.py"
      if [[ "${TARGET}" == "global" ]]; then
        root_dir="${CODEX_HOME:-${HOME}/.codex}"
        script_ref="${root_dir}/test-safety-net/scripts/guard_test_readonly.py"
      fi
      install_skills_into "${root_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${root_dir}/test-safety-net/scripts"
      write_hook_with_path \
        "${REPO_ROOT}/harnesses/codex/hooks.json" \
        "${root_dir}/hooks.json" \
        ".codex/test-safety-net/scripts/guard_test_readonly.py" \
        "${script_ref}"
      if [[ "${TARGET}" == "project" && ! -f "${DEST_REPO}/AGENTS.md" ]]; then
        exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/AGENTS.md"
      fi
      echo "[install:codex] Skills + PreToolUse hook (Bash|apply_patch) installed at ${root_dir}"
      ;;

    grok-build|grok|cursor)
      # Grok Build (formerly Cursor) supports BOTH native `.grok/` (Terminal UI) and `.cursor/` (Agents Window compat)
      local grok_dir="${DEST_REPO}/.grok"
      local grok_ref=".grok/test-safety-net/scripts/guard_test_readonly.py"
      local compat_dir="${DEST_REPO}/.cursor"
      local compat_ref=".cursor/test-safety-net/scripts/guard_test_readonly.py"
      if [[ "${TARGET}" == "global" ]]; then
        grok_dir="${HOME}/.grok"
        grok_ref="${grok_dir}/test-safety-net/scripts/guard_test_readonly.py"
        compat_dir="${HOME}/.cursor"
        compat_ref="${compat_dir}/test-safety-net/scripts/guard_test_readonly.py"
      fi
      # 1. Native .grok/ layout
      install_skills_into "${grok_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${grok_dir}/test-safety-net/scripts"
      write_hook_with_path \
        "${REPO_ROOT}/harnesses/grok-build/grok-hooks.json" \
        "${grok_dir}/hooks/test-safety-net.json" \
        ".grok/test-safety-net/scripts/guard_test_readonly.py" \
        "${grok_ref}"
      exec_or_echo mkdir -p "${grok_dir}/rules"
      exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${grok_dir}/rules/test-safety-net.md"
      # 2. Agents Window (.cursor/) compatibility layout
      install_skills_into "${compat_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${compat_dir}/test-safety-net/scripts"
      write_hook_with_path \
        "${REPO_ROOT}/harnesses/grok-build/cursor-hooks.json" \
        "${compat_dir}/hooks.json" \
        ".cursor/test-safety-net/scripts/guard_test_readonly.py" \
        "${compat_ref}"
      exec_or_echo mkdir -p "${compat_dir}/rules"
      exec_or_echo cp "${REPO_ROOT}/harnesses/grok-build/test-safety-net.mdc" "${compat_dir}/rules/test-safety-net.mdc"
      echo "[install:grok-build] Native .grok/ + Agents Window (.cursor/) Skills, Rules & Hooks installed"
      ;;

    gemini)
      local root_dir="${DEST_REPO}/.gemini"
      local script_ref=".gemini/test-safety-net/scripts/guard_test_readonly.py"
      if [[ "${TARGET}" == "global" ]]; then
        root_dir="${HOME}/.gemini"
        script_ref="${root_dir}/test-safety-net/scripts/guard_test_readonly.py"
      fi
      install_skills_into "${root_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${root_dir}/test-safety-net/scripts"
      write_hook_with_path \
        "${REPO_ROOT}/harnesses/gemini/settings.hooks.json" \
        "${root_dir}/settings.hooks.json" \
        ".gemini/test-safety-net/scripts/guard_test_readonly.py" \
        "${script_ref}"
      if [[ "${TARGET}" == "project" && ! -f "${DEST_REPO}/GEMINI.md" ]]; then
        exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/GEMINI.md"
      fi
      echo "[install:gemini] Skills + BeforeTool hook snippet installed at ${root_dir} (or install repo directly as Gemini extension via gemini-extension.json)"
      ;;

    copilot)
      local root_dir="${DEST_REPO}/.github"
      install_skills_into "${root_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${root_dir}/test-safety-net/scripts"
      exec_or_echo mkdir -p "${root_dir}/hooks"
      exec_or_echo cp "${REPO_ROOT}/harnesses/copilot/test-safety-net.hooks.json" "${root_dir}/hooks/test-safety-net.json"
      if [[ ! -f "${root_dir}/copilot-instructions.md" ]]; then
        exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${root_dir}/copilot-instructions.md"
      fi
      echo "[install:copilot] Skills + .github/hooks/test-safety-net.json installed at ${root_dir}"
      ;;

    windsurf)
      local root_dir="${DEST_REPO}/.windsurf"
      local script_ref=".windsurf/test-safety-net/scripts/guard_test_readonly.py"
      if [[ "${TARGET}" == "global" ]]; then
        root_dir="${HOME}/.codeium/windsurf"
        script_ref="${root_dir}/test-safety-net/scripts/guard_test_readonly.py"
      fi
      install_skills_into "${root_dir}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${root_dir}/test-safety-net/scripts"
      write_hook_with_path \
        "${REPO_ROOT}/harnesses/windsurf/hooks.json" \
        "${root_dir}/hooks.json" \
        ".windsurf/test-safety-net/scripts/guard_test_readonly.py" \
        "${script_ref}"
      exec_or_echo mkdir -p "${root_dir}/rules"
      exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${root_dir}/rules/test-safety-net.md"
      echo "[install:windsurf] Skills + Rules + Cascade Hooks (pre_write_code/pre_run_command) installed at ${root_dir}"
      ;;

    opencode)
      local root_dir="${DEST_REPO}/.opencode"
      [[ "${TARGET}" == "global" ]] && root_dir="${HOME}/.config/opencode"
      install_skills_into "${DEST_REPO}/.agents/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${root_dir}/test-safety-net/scripts"
      exec_or_echo mkdir -p "${root_dir}/plugins"
      exec_or_echo cp "${REPO_ROOT}/harnesses/opencode/test-safety-net.ts" "${root_dir}/plugins/test-safety-net.ts"
      if [[ "${TARGET}" == "project" && ! -f "${DEST_REPO}/AGENTS.md" ]]; then
        exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/AGENTS.md"
      fi
      echo "[install:opencode] Skills + tool.execute.before plugin installed at ${root_dir}"
      ;;

    cline)
      install_skills_into "${DEST_REPO}/.agents/skills"
      exec_or_echo mkdir -p "${DEST_REPO}/.clinerules"
      exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/.clinerules/test-safety-net.md"
      install_dir_or_link "${REPO_ROOT}/scripts" "${DEST_REPO}/.agents/test-safety-net/scripts"
      echo "[install:cline] Rules (.clinerules) + Skills + scripts installed"
      ;;

    roo)
      install_skills_into "${DEST_REPO}/.agents/skills"
      exec_or_echo mkdir -p "${DEST_REPO}/.roo/rules"
      exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/.roo/rules/test-safety-net.md"
      install_dir_or_link "${REPO_ROOT}/scripts" "${DEST_REPO}/.agents/test-safety-net/scripts"
      echo "[install:roo] Rules (.roo/rules) + Skills + scripts installed"
      ;;

    universal)
      local dst="${DEST_REPO}/.agents"
      install_skills_into "${dst}/skills"
      install_dir_or_link "${REPO_ROOT}/scripts" "${dst}/test-safety-net/scripts"
      exec_or_echo mkdir -p "${dst}/rules"
      exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${dst}/rules/test-safety-net.md"
      if [[ ! -f "${DEST_REPO}/AGENTS.md" ]]; then
        exec_or_echo cp "${REPO_ROOT}/rules/AGENTS.md" "${DEST_REPO}/AGENTS.md"
      fi
      echo "[install:universal] Skills + AGENTS.md + scripts installed into ${dst}"
      ;;

    all)
      for p in antigravity claude codex grok-build gemini copilot windsurf opencode universal; do
        install_one_platform "${p}"
      done
      ;;

    *)
      echo "Unsupported --platform: ${platform}" >&2
      echo "Supported: antigravity, claude, codex, grok-build (alias: grok, cursor), gemini, copilot, windsurf, opencode, cline, roo, universal, all" >&2
      exit 1 ;;
  esac
}

IFS=',' read -r -a PLATFORM_LIST <<< "${PLATFORMS_CSV}"
for p in "${PLATFORM_LIST[@]}"; do
  p="$(echo "${p}" | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')"
  [[ -z "${p}" ]] && continue
  install_one_platform "${p}"
done
