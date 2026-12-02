#!/usr/bin/env python3
"""Generate `.safety-net/config.json` tailored to ANY repository & user conventions.

Auto-detects 20+ mainstream & niche languages plus generic build tools, while
letting the user override every command, glob, or rule to match their exact habits.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PRESETS: dict[str, dict[str, Any]] = {
    "go": {
        "paths": {"test_globs": ["**/*_test.go", "tests/**"], "src_globs": ["**/*.go"]},
        "commands": {
            "l0_check": "golangci-lint run ./...",
            "l1_test": "go test -race -count=1 ./...",
            "l1_flake_cmd": "go test -race -shuffle=on -count=100 ./...",
            "mutation_cmd": "gremlins unleash --threshold-efficacy 80",
        },
    },
    "rust": {
        "paths": {"test_globs": ["tests/**", "**/*_test.rs"], "src_globs": ["src/**"]},
        "commands": {
            "l0_check": "cargo clippy --all-targets -- -D warnings",
            "l1_test": "cargo nextest run",
            "l1_flake_cmd": "cargo nextest run --stress-count 100",
            "mutation_cmd": "cargo mutants --in-diff git.diff",
        },
    },
    "ts": {
        "paths": {"test_globs": ["tests/**", "**/*.test.ts", "**/*.spec.ts"], "src_globs": ["src/**"]},
        "commands": {
            "l0_check": "npx tsc --noEmit && npx biome check .",
            "l1_test": "npx vitest run --retry 0",
            "l1_flake_cmd": "npx vitest run --sequence.shuffle --retry 0",
            "mutation_cmd": "npx stryker run --incremental --thresholds.break 80",
        },
    },
    "python": {
        "paths": {"test_globs": ["tests/**", "**/test_*.py", "**/*_test.py"], "src_globs": ["src/**"]},
        "commands": {
            "l0_check": "pyright && ruff check .",
            "l1_test": "pytest --disable-socket",
            "l1_flake_cmd": "pytest --disable-socket --count=100",
            "mutation_cmd": "mutmut run",
        },
    },
    "cpp": {
        "paths": {"test_globs": ["tests/**", "**/*_test.cpp", "**/*_test.c"], "src_globs": ["src/**", "include/**"]},
        "commands": {
            "l0_check": "cmake --preset strict-asan-ubsan && cmake --build --preset strict-asan-ubsan",
            "l1_test": "ctest --preset strict-asan-ubsan",
            "l1_flake_cmd": "ctest --test-dir build/asan-ubsan --schedule-random --repeat until-fail:100",
            "mutation_cmd": "",
        },
    },
    "zig": {
        "paths": {"test_globs": ["tests/**", "**/*_test.zig"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "zig build", "l1_test": "zig build test", "l1_flake_cmd": "zig build test"},
    },
    "elixir": {
        "paths": {"test_globs": ["test/**", "**/*_test.exs"], "src_globs": ["lib/**"]},
        "commands": {"l0_check": "mix compile --warnings-as-errors", "l1_test": "mix test", "l1_flake_cmd": "mix test --seed {seed}"},
    },
    "gleam": {
        "paths": {"test_globs": ["test/**"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "gleam check", "l1_test": "gleam test", "l1_flake_cmd": "gleam test"},
    },
    "swift": {
        "paths": {"test_globs": ["Tests/**"], "src_globs": ["Sources/**"]},
        "commands": {"l0_check": "swift build -Xswiftc -warnings-as-errors", "l1_test": "swift test --parallel"},
    },
    "haskell": {
        "paths": {"test_globs": ["test/**"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "cabal build --ghc-options=-Werror", "l1_test": "cabal test all"},
    },
    "ocaml": {
        "paths": {"test_globs": ["test/**"], "src_globs": ["lib/**", "bin/**"]},
        "commands": {"l0_check": "dune build", "l1_test": "dune runtest --force"},
    },
    "solidity": {
        "paths": {"test_globs": ["test/**", "**/*.t.sol"], "src_globs": ["src/**", "contracts/**"]},
        "commands": {"l0_check": "forge build --deny-warnings", "l1_test": "forge test"},
    },
    "jvm": {
        "paths": {"test_globs": ["src/test/**", "**/*Test.java", "**/*Test.kt", "**/*Spec.scala"], "src_globs": ["src/main/**"]},
        "commands": {"l0_check": "./gradlew check", "l1_test": "./gradlew test", "mutation_cmd": "./gradlew pitest"},
    },
    "dotnet": {
        "paths": {"test_globs": ["tests/**", "**/*Tests.cs", "**/*Tests.fs"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "dotnet build -warnaserror", "l1_test": "dotnet test", "mutation_cmd": "dotnet stryker --break-at 80"},
    },
    "ruby": {
        "paths": {"test_globs": ["spec/**", "test/**", "**/*_spec.rb"], "src_globs": ["lib/**", "app/**"]},
        "commands": {"l0_check": "bundle exec rubocop", "l1_test": "bundle exec rspec", "l1_flake_cmd": "bundle exec rspec --order rand:{seed}", "mutation_cmd": "bundle exec mutant run"},
    },
    "php": {
        "paths": {"test_globs": ["tests/**", "**/*Test.php"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "vendor/bin/phpstan analyse --level=max", "l1_test": "vendor/bin/phpunit", "l1_flake_cmd": "vendor/bin/phpunit --order-by=random --random-order-seed={seed}", "mutation_cmd": "vendor/bin/infection --min-msi=80"},
    },
    "dart": {
        "paths": {"test_globs": ["test/**", "**/*_test.dart"], "src_globs": ["lib/**"]},
        "commands": {"l0_check": "dart analyze --fatal-infos", "l1_test": "dart test", "l1_flake_cmd": "dart test --test-randomize-ordering-seed=random"},
    },
    "lua": {
        "paths": {"test_globs": ["spec/**", "tests/**", "**/*_spec.lua"], "src_globs": ["src/**", "lua/**"]},
        "commands": {"l0_check": "", "l1_test": "busted"},
    },
    "nim": {
        "paths": {"test_globs": ["tests/**"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "nim check src/main.nim", "l1_test": "nimble test"},
    },
    "julia": {
        "paths": {"test_globs": ["test/**"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "", "l1_test": "julia --project=. -e 'using Pkg; Pkg.test()'"},
    },
    "move": {
        "paths": {"test_globs": ["tests/**"], "src_globs": ["sources/**"]},
        "commands": {"l0_check": "sui move build", "l1_test": "sui move test"},
    },
    "custom": {
        "paths": {"test_globs": ["tests/**"], "src_globs": ["src/**"]},
        "commands": {"l0_check": "", "l1_test": "", "l1_flake_cmd": "", "mutation_cmd": ""},
    },
}


def detect_repo_language(repo: Path) -> str:
    markers = (
        ("go.mod", "go"),
        ("Cargo.toml", "rust"),
        ("package.json", "ts"),
        ("pyproject.toml", "python"),
        ("pytest.ini", "python"),
        ("CMakeLists.txt", "cpp"),
        ("build.zig", "zig"),
        ("mix.exs", "elixir"),
        ("gleam.toml", "gleam"),
        ("Package.swift", "swift"),
        ("stack.yaml", "haskell"),
        ("dune-project", "ocaml"),
        ("foundry.toml", "solidity"),
        ("pom.xml", "jvm"),
        ("build.gradle", "jvm"),
        ("build.gradle.kts", "jvm"),
        ("Gemfile", "ruby"),
        ("composer.json", "php"),
        ("pubspec.yaml", "dart"),
        ("Move.toml", "move"),
        ("Project.toml", "julia"),
    )
    for fname, lang in markers:
        if (repo / fname).exists():
            return lang
    return "custom"


def build_config(
    language: str,
    mode: str = "impl",
    l0_check: str = "",
    l1_test: str = "",
    mutation_cmd: str = "",
    test_globs: list[str] | None = None,
    src_globs: list[str] | None = None,
) -> dict[str, Any]:
    preset = PRESETS.get(language, PRESETS["custom"])
    cfg: dict[str, Any] = {
        "language": language,
        "mode": mode,
        "paths": {
            "test_globs": list(test_globs) if test_globs else list(preset["paths"]["test_globs"]),
            "src_globs": list(src_globs) if src_globs else list(preset["paths"]["src_globs"]),
            "snapshot_globs": ["**/*.snap", "**/*.golden", "**/*.approved.*", "tests/golden_corpus/**"],
            "extra_protected_globs": [],
            "exclude_globs": [],
        },
        "commands": {
            "l0_check": l0_check or preset["commands"].get("l0_check", ""),
            "l1_test": l1_test or preset["commands"].get("l1_test", ""),
            "l1_flake_cmd": preset["commands"].get("l1_flake_cmd", ""),
            "l2_contract": "",
            "l3_e2e": "",
            "l4_pbt": "",
            "l4_dst": "",
            "mutation_cmd": mutation_cmd or preset["commands"].get("mutation_cmd", ""),
            "callgraph_export": "",
        },
        "rules": {
            "min_mutation_score": 80,
            "flake_count": 100,
            "quarantine_sla_hours": 72,
            "custom_snapshot_update_patterns": [],
            "custom_sleep_patterns": [],
            "custom_exit_zero_patterns": [],
            "custom_fn_def_patterns": [],
        },
    }
    return cfg


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize .safety-net/config.json for any language")
    parser.add_argument("--repo", default=".", help="Target repository directory")
    parser.add_argument("--lang", default="auto", help="Language preset or custom name (e.g. zig, gleam, nim, ada, custom)")
    parser.add_argument("--mode", choices=("impl", "strict", "spec"), default="impl")
    parser.add_argument("--l0-cmd", default="", help="Override L0 compiler/linter command")
    parser.add_argument("--l1-cmd", default="", help="Override L1 fast test command")
    parser.add_argument("--mutation-cmd", default="", help="Override mutation testing command")
    parser.add_argument("--test-glob", action="append", default=[], help="Custom test file glob (repeatable)")
    parser.add_argument("--src-glob", action="append", default=[], help="Custom source file glob (repeatable)")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON without writing file")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    lang = detect_repo_language(repo) if args.lang == "auto" else args.lang.lower()
    cfg = build_config(
        language=lang,
        mode=args.mode,
        l0_check=args.l0_cmd,
        l1_test=args.l1_cmd,
        mutation_cmd=args.mutation_cmd,
        test_globs=args.test_glob or None,
        src_globs=args.src_glob or None,
    )
    rendered = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
    if args.dry_run:
        print(rendered, end="")
        return 0
    out_path = repo / ".safety-net" / "config.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    print(f"Wrote {out_path} (language={lang}, mode={args.mode})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
