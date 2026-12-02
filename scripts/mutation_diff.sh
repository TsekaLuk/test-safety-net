#!/usr/bin/env bash
set -euo pipefail

# Universal Diff-Based / Incremental Mutation Testing Gate (All Languages + LLM Fallback)
# Precedence:
#   1. Explicit CLI `--cmd "<command>"`
#   2. `.safety-net/config.json` (`commands.mutation_cmd`)
#   3. Native mutation tool auto-detection (Go, Rust, TS, Python, C/C++, JVM, .NET, Ruby, PHP, Solidity, Elixir, Haskell)
#   4. Language-Agnostic Fallback: emits diff slice for Dual-Agent LLM Semantic Mutation (Meta ACH protocol)
#
# Usage: ./scripts/mutation_diff.sh [--cmd "..."] [--lang auto|...] [--base main] [--min-score 80] [--dry-run]

LANG_MODE="auto"
BASE_REF="main"
MIN_SCORE=""
CUSTOM_CMD=""
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cmd)       CUSTOM_CMD="$2"; shift 2 ;;
    --lang)      LANG_MODE="$2"; shift 2 ;;
    --base)      BASE_REF="$2"; shift 2 ;;
    --min-score) MIN_SCORE="$2"; shift 2 ;;
    --dry-run)   DRY_RUN=1; shift ;;
    -h|--help)
      echo "Usage: $0 [--cmd 'custom mutation cmd'] [--lang auto|...] [--base main] [--min-score 80] [--dry-run]"
      exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

# Read optional user preferences from .safety-net/config.json
if [[ -f ".safety-net/config.json" ]] && command -v python3 >/dev/null 2>&1; then
  CFG_OUT="$(python3 -c '
import json
d = json.load(open(".safety-net/config.json", encoding="utf-8"))
print(d.get("commands", {}).get("mutation_cmd") or "")
print(d.get("language") or "auto")
print(d.get("rules", {}).get("min_mutation_score") or 80)
' 2>/dev/null || true)"
  CFG_CMD="$(printf '%s\n' "${CFG_OUT}" | sed -n '1p')"
  CFG_LANG="$(printf '%s\n' "${CFG_OUT}" | sed -n '2p')"
  CFG_SCORE="$(printf '%s\n' "${CFG_OUT}" | sed -n '3p')"
  [[ -z "${CUSTOM_CMD}" && -n "${CFG_CMD}" ]] && CUSTOM_CMD="${CFG_CMD}"
  [[ "${LANG_MODE}" == "auto" && -n "${CFG_LANG}" && "${CFG_LANG}" != "auto" ]] && LANG_MODE="${CFG_LANG}"
  [[ -z "${MIN_SCORE}" && -n "${CFG_SCORE}" ]] && MIN_SCORE="${CFG_SCORE}"
fi

MIN_SCORE="${MIN_SCORE:-80}"

run_cmd() {
  echo "[mutation-gate:${LANG_MODE}] $*"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    "$@"
  fi
}

if [[ -n "${CUSTOM_CMD}" ]]; then
  echo "[mutation-gate:custom] ${CUSTOM_CMD} (target >= ${MIN_SCORE}%)"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    sh -c "${CUSTOM_CMD}"
  fi
  exit 0
fi

detect_lang() {
  if [[ -f "Cargo.toml" ]]; then echo "rust"
  elif [[ -f "package.json" ]]; then echo "ts"
  elif [[ -f "go.mod" ]]; then echo "go"
  elif [[ -f "pyproject.toml" || -f "pytest.ini" || -f "setup.py" ]]; then echo "python"
  elif [[ -f "CMakeLists.txt" ]]; then echo "cpp"
  elif [[ -f "pom.xml" || -f "build.gradle" || -f "build.gradle.kts" ]]; then echo "jvm"
  elif compgen -G "*.sln" >/dev/null 2>&1 || compgen -G "*.csproj" >/dev/null 2>&1; then echo "dotnet"
  elif [[ -f "Gemfile" ]]; then echo "ruby"
  elif [[ -f "composer.json" ]]; then echo "php"
  elif [[ -f "foundry.toml" ]]; then echo "solidity"
  elif [[ -f "mix.exs" ]]; then echo "elixir"
  else echo "llm-semantic"
  fi
}

if [[ "${LANG_MODE}" == "auto" ]]; then
  LANG_MODE="$(detect_lang)"
fi

emit_llm_semantic_fallback() {
  echo "[mutation-gate:llm-semantic] No native syntax mutation tool configured for '${LANG_MODE}'."
  echo "[mutation-gate:llm-semantic] Falling back to Language-Agnostic Dual-Agent Semantic Mutation (Meta ACH protocol):"
  echo "  1. Inspect changed production hunks against '${BASE_REF}'."
  echo "  2. Generate >= 10 realistic semantic fault mutants targeting domain invariants, boundary conditions, and error paths."
  echo "  3. Filter equivalent (no-op) mutants."
  echo "  4. Execute your L1 test command against each mutant and enforce kill rate >= ${MIN_SCORE}%."
  echo "  Tip: Set commands.mutation_cmd in .safety-net/config.json to wire any custom mutation tool."
}

case "${LANG_MODE}" in
  rust)
    DIFF_FILE="$(mktemp)"
    trap 'rm -f "${DIFF_FILE}"' EXIT
    if [[ "${DRY_RUN}" -eq 0 ]]; then
      git diff "${BASE_REF}...HEAD" > "${DIFF_FILE}"
      if [[ ! -s "${DIFF_FILE}" ]]; then
        echo "[mutation-gate:rust] Empty diff against ${BASE_REF}; nothing to mutate."
        exit 0
      fi
    fi
    run_cmd cargo mutants --in-diff "${DIFF_FILE}" --no-shuffle=false
    ;;
  ts|js)
    run_cmd npx stryker run --incremental --thresholds.break "${MIN_SCORE}"
    ;;
  go)
    if command -v gremlins >/dev/null 2>&1 || [[ "${DRY_RUN}" -eq 1 ]]; then
      run_cmd gremlins unleash --diff "${BASE_REF}" --threshold-efficacy "${MIN_SCORE}"
    else
      emit_llm_semantic_fallback
    fi
    ;;
  python)
    CHANGED_PY="src/"
    if [[ "${DRY_RUN}" -eq 0 ]]; then
      CHANGED_PY="$(git diff --name-only "${BASE_REF}...HEAD" -- '*.py' ':!*test*' | tr '\n' ',' | sed 's/,$//')"
      if [[ -z "${CHANGED_PY}" ]]; then
        echo "[mutation-gate:python] No non-test Python files changed against ${BASE_REF}."
        exit 0
      fi
    fi
    run_cmd mutmut run --paths-to-mutate "${CHANGED_PY}"
    ;;
  cpp|c)
    if command -v mull-runner >/dev/null 2>&1 || [[ "${DRY_RUN}" -eq 1 ]]; then
      run_cmd mull-runner --ld-search-path=/usr/lib ./build/unit_tests
    elif command -v dextool >/dev/null 2>&1; then
      run_cmd dextool mutate analyze
      run_cmd dextool mutate test
    else
      emit_llm_semantic_fallback
    fi
    ;;
  jvm|java|kotlin|scala)
    if [[ -f "gradlew" ]]; then
      run_cmd ./gradlew pitest
    else
      run_cmd mvn test-compile org.pitest:pitest-maven:mutationCoverage
    fi
    ;;
  dotnet|csharp|fsharp)
    run_cmd dotnet stryker --since:"${BASE_REF}" --break-at "${MIN_SCORE}"
    ;;
  ruby)
    run_cmd bundle exec mutant run --since "${BASE_REF}"
    ;;
  php)
    run_cmd vendor/bin/infection --git-diff-lines --git-diff-base="${BASE_REF}" --min-msi="${MIN_SCORE}"
    ;;
  solidity)
    if command -v gambit >/dev/null 2>&1 || [[ "${DRY_RUN}" -eq 1 ]]; then
      run_cmd gambit mutate
    else
      emit_llm_semantic_fallback
    fi
    ;;
  *)
    emit_llm_semantic_fallback
    ;;
esac
