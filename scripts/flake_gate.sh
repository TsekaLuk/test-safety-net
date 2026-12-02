#!/usr/bin/env bash
set -euo pipefail

# Universal 100x Shuffled Parallel Flake Admission Gate (All Languages + Custom Commands)
# Precedence:
#   1. Explicit CLI `--cmd "<command>"`
#   2. `.safety-net/config.json` (`commands.l1_flake_cmd` or `commands.l1_test`)
#   3. Auto-detected language/build-tool presets (20+ mainstream & niche languages + just/make/bazel/nix)
#
# Usage:
#   ./scripts/flake_gate.sh [--cmd "..."] [--lang auto|...] [--count 100] [--target PATTERN] [--build-dir build] [--dry-run]

LANG_MODE="auto"
COUNT=""
TARGET=""
BUILD_DIR="build"
CUSTOM_CMD=""
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cmd)       CUSTOM_CMD="$2"; shift 2 ;;
    --lang)      LANG_MODE="$2"; shift 2 ;;
    --count)     COUNT="$2"; shift 2 ;;
    --target)    TARGET="$2"; shift 2 ;;
    --build-dir) BUILD_DIR="$2"; shift 2 ;;
    --dry-run)   DRY_RUN=1; shift ;;
    -h|--help)
      echo "Usage: $0 [--cmd 'custom test command'] [--lang auto|go|rust|ts|python|cpp|zig|elixir|gleam|swift|jvm|dotnet|ruby|php|dart|haskell|ocaml|solidity|just|make|bazel|nix] [--count 100] [--target PATTERN] [--build-dir build] [--dry-run]"
      exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

# Read optional user preferences from .safety-net/config.json
if [[ -f ".safety-net/config.json" ]] && command -v python3 >/dev/null 2>&1; then
  CFG_JSON="$(python3 -c '
import json
d = json.load(open(".safety-net/config.json", encoding="utf-8"))
cmds = d.get("commands", {})
rules = d.get("rules", {})
print(cmds.get("l1_flake_cmd") or cmds.get("l1_test") or "")
print(d.get("language") or "auto")
print(rules.get("flake_count") or 100)
' 2>/dev/null || true)"
  CFG_CMD="$(printf '%s\n' "${CFG_JSON}" | sed -n '1p')"
  CFG_LANG="$(printf '%s\n' "${CFG_JSON}" | sed -n '2p')"
  CFG_COUNT="$(printf '%s\n' "${CFG_JSON}" | sed -n '3p')"
  [[ -z "${CUSTOM_CMD}" && -n "${CFG_CMD}" ]] && CUSTOM_CMD="${CFG_CMD}"
  [[ "${LANG_MODE}" == "auto" && -n "${CFG_LANG}" && "${CFG_LANG}" != "auto" ]] && LANG_MODE="${CFG_LANG}"
  [[ -z "${COUNT}" && -n "${CFG_COUNT}" ]] && COUNT="${CFG_COUNT}"
fi

COUNT="${COUNT:-100}"

run_cmd() {
  echo "[flake-gate:${LANG_MODE}] $*"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    "$@"
  fi
}

run_shell_loop() {
  local label="$1"
  local cmd_tpl="$2"
  if [[ "${DRY_RUN}" -eq 1 ]]; then
    echo "[flake-gate:${label}] ${cmd_tpl} (x${COUNT})"
    return 0
  fi
  for ((i=1; i<=COUNT; i++)); do
    local seed="${i}$((RANDOM))"
    local rendered="${cmd_tpl//\{seed\}/${seed}}"
    rendered="${rendered//\{target\}/${TARGET}}"
    echo "[flake-gate:${label}] iteration ${i}/${COUNT}"
    sh -c "${rendered}"
  done
}

# Priority 1 & 2: User-defined custom command (works for literally ANY language or custom runner)
if [[ -n "${CUSTOM_CMD}" ]]; then
  run_shell_loop "custom" "${CUSTOM_CMD}"
  exit 0
fi

detect_lang() {
  if [[ -f "go.mod" ]]; then echo "go"
  elif [[ -f "Cargo.toml" ]]; then echo "rust"
  elif [[ -f "package.json" ]]; then echo "ts"
  elif [[ -f "pyproject.toml" || -f "pytest.ini" || -f "setup.py" ]]; then echo "python"
  elif [[ -f "CMakeLists.txt" ]]; then echo "cpp"
  elif [[ -f "build.zig" ]]; then echo "zig"
  elif [[ -f "mix.exs" ]]; then echo "elixir"
  elif [[ -f "gleam.toml" ]]; then echo "gleam"
  elif [[ -f "Package.swift" ]]; then echo "swift"
  elif [[ -f "pom.xml" || -f "build.gradle" || -f "build.gradle.kts" ]]; then echo "jvm"
  elif compgen -G "*.sln" >/dev/null 2>&1 || compgen -G "*.csproj" >/dev/null 2>&1 || compgen -G "*.fsproj" >/dev/null 2>&1; then echo "dotnet"
  elif [[ -f "Gemfile" ]]; then echo "ruby"
  elif [[ -f "composer.json" ]]; then echo "php"
  elif [[ -f "pubspec.yaml" ]]; then echo "dart"
  elif [[ -f "stack.yaml" ]] || compgen -G "*.cabal" >/dev/null 2>&1; then echo "haskell"
  elif [[ -f "dune-project" ]]; then echo "ocaml"
  elif [[ -f "foundry.toml" ]]; then echo "solidity"
  elif [[ -f "justfile" || -f "Justfile" ]]; then echo "just"
  elif [[ -f "Makefile" ]]; then echo "make"
  elif [[ -f "WORKSPACE" || -f "MODULE.bazel" ]]; then echo "bazel"
  elif [[ -f "flake.nix" ]]; then echo "nix"
  else echo "unknown"
  fi
}

if [[ "${LANG_MODE}" == "auto" ]]; then
  LANG_MODE="$(detect_lang)"
fi

case "${LANG_MODE}" in
  go)
    PKG="${TARGET:-./...}"
    run_cmd go test -race -shuffle=on -count="${COUNT}" "${PKG}"
    ;;
  rust)
    if command -v cargo-nextest >/dev/null 2>&1 || [[ "${DRY_RUN}" -eq 1 ]]; then
      if [[ -n "${TARGET}" ]]; then
        run_cmd cargo nextest run --stress-count "${COUNT}" "${TARGET}"
      else
        run_cmd cargo nextest run --stress-count "${COUNT}"
      fi
    else
      run_shell_loop "rust" "cargo test ${TARGET} -- --shuffle"
    fi
    ;;
  ts|js|bun|deno)
    run_shell_loop "ts" "npx vitest run --sequence.shuffle --retry 0 ${TARGET}"
    ;;
  python)
    if python3 -c "import pytest_randomly, pytest_repeat" >/dev/null 2>&1 || [[ "${DRY_RUN}" -eq 1 ]]; then
      run_cmd pytest --disable-socket --count="${COUNT}" ${TARGET}
    else
      run_shell_loop "python" "pytest ${TARGET}"
    fi
    ;;
  cpp|c)
    if [[ -n "${TARGET}" ]]; then
      run_cmd ctest --test-dir "${BUILD_DIR}" --output-on-failure --schedule-random --repeat "until-fail:${COUNT}" -R "${TARGET}"
    else
      run_cmd ctest --test-dir "${BUILD_DIR}" --output-on-failure --schedule-random --repeat "until-fail:${COUNT}"
    fi
    ;;
  zig)      run_shell_loop "zig" "zig build test" ;;
  elixir)   run_shell_loop "elixir" "mix test --seed {seed} ${TARGET}" ;;
  gleam)    run_shell_loop "gleam" "gleam test" ;;
  swift)    run_shell_loop "swift" "swift test --parallel ${TARGET:+--filter ${TARGET}}" ;;
  jvm|java|kotlin|scala)
    if [[ -f "gradlew" ]]; then
      run_shell_loop "jvm" "./gradlew test --rerun-tasks ${TARGET:+--tests ${TARGET}}"
    else
      run_shell_loop "jvm" "mvn test ${TARGET:+-Dtest=${TARGET}}"
    fi
    ;;
  dotnet|csharp|fsharp) run_shell_loop "dotnet" "dotnet test ${TARGET:+--filter ${TARGET}}" ;;
  ruby)     run_shell_loop "ruby" "bundle exec rspec --order rand:{seed} ${TARGET}" ;;
  php)      run_shell_loop "php" "vendor/bin/phpunit --order-by=random --random-order-seed={seed} ${TARGET}" ;;
  dart|flutter) run_shell_loop "dart" "dart test --test-randomize-ordering-seed=random ${TARGET}" ;;
  haskell)  run_shell_loop "haskell" "cabal test all" ;;
  ocaml)    run_shell_loop "ocaml" "dune runtest --force" ;;
  solidity) run_shell_loop "solidity" "forge test ${TARGET:+--match-test ${TARGET}}" ;;
  just)     run_shell_loop "just" "just test" ;;
  make)     run_shell_loop "make" "make test" ;;
  bazel)    run_cmd bazel test --runs_per_test="${COUNT}" "${TARGET:-//...}" ;;
  nix)      run_shell_loop "nix" "nix flake check" ;;
  *)
    echo "Unknown project type. Pass --cmd '<your test command>' or set commands.l1_test in .safety-net/config.json." >&2
    exit 1 ;;
esac
