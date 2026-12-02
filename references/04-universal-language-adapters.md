# Universal Language Adapter Guide (Mainstream, Niche & Custom DSLs)

The 5-layer testing safety net is **language-agnostic by design**. User habits and repository conventions always take precedence over built-in defaults via `.safety-net/config.json`.

---

## 1. Resolution Priority (User Habits First)

Every script in `scripts/` resolves configuration in strict priority order:
1. **Explicit CLI override** (`--cmd`, `--edges`, `--dot`, `--tap`, `--junit`)
2. **Project `.safety-net/config.json`** (generated via `scripts/init_config.py` or edited by hand)
3. **Built-in auto-detection** (20+ language presets + generic `just` / `make` / `bazel` / `nix`)
4. **Universal Zero-Tooling Fallbacks** (works on literally any language, including proprietary or emerging DSLs)

---

## 2. Unified Language Mapping Reference (All Languages Equal)

| Language | L0 Strict Guardrail | L1 Hermetic Runner | L3 Snapshot / Golden | L4 PBT / Fuzz | Mutation Tool (or Fallback) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Go** | `golangci-lint` (`staticcheck`, `exhaustive`) | `go test -race -count=1` | `goldie` / `go-snaps` / Playwright | `pgregory.net/rapid` / `go test -fuzz` | `gremlins` / LLM Semantic Mutation |
| **Rust** | `clippy` (`deny(unwrap_used)`, `pedantic`) | `cargo nextest run` | `insta` / Playwright | `proptest` / `cargo-fuzz` / `turmoil` / `madsim` | `cargo-mutants` |
| **TypeScript / JS** | `tsc --strict` + `noUncheckedIndexedAccess` + Biome | `vitest run` (or user runner) | `vitest` snapshot / Playwright | `fast-check` | `Stryker` |
| **Python** | `pyright --strict` + `ruff` + `Pydantic` | `pytest --disable-socket` | `syrupy` / Playwright | `Hypothesis` / `Schemathesis` | `mutmut` / `cosmic-ray` |
| **C / C++** | `-Wall -Wextra -Werror` + `clang-tidy` + ASan/UBSan/TSan | `ctest` + GoogleTest / Catch2 / Unity | `ApprovalTests.cpp` / Golden Corpus | `RapidCheck` / `libFuzzer` | `mull-cxx` / `dextool` / LLM Semantic |
| **Zig** | `zig build` (comptime + zero UB) | `zig build test` | File golden diff | `std.testing.fuzz` | LLM Semantic Mutation (Meta ACH) |
| **Elixir / Erlang** | `mix compile --warnings-as-errors` + Dialyxir | `mix test --seed` | `ExUnit` / `Mneme` | `StreamData` / `PropEr` | `ex_mutate` / LLM Semantic Mutation |
| **Gleam** | `gleam check` (HM strong types) | `gleam test` | `birdie` (`birdie accept` gated) | `qcheck` | LLM Semantic Mutation |
| **Haskell** | `ghc -Wall -Werror` | `cabal test` / `stack test` | `tasty-golden` | `QuickCheck` / `Hedgehog` | `mu2` / LLM Semantic Mutation |
| **OCaml** | `dune build` (strict types) | `dune runtest --force` | `ppx_expect` (`dune promote` gated) | `QCheck` / `Crowbar` | LLM Semantic Mutation |
| **Java / Kotlin / Scala** | `-Werror`, NullAway / Detekt / WartRemover | Gradle/Maven JUnit5 | `ApprovalTests` / `Verify` | `jqwik` / `Kotest` / `ScalaCheck` | `PITest` / `Stryker4s` |
| **C# / F# (.NET)** | `<TreatWarningsAsErrors>true` + nullable | `dotnet test` | `Verify` | `FsCheck` / `CsCheck` | `Stryker.NET` |
| **Swift** | `-warnings-as-errors`, strict concurrency | `swift test --parallel` | `swift-snapshot-testing` | `SwiftCheck` | `Muter` / LLM Semantic Mutation |
| **Ruby** | Sorbet / Steep + RuboCop | `rspec --order rand` | `Approvals` / VCR | `Rantly` | `mutant` |
| **PHP** | PHPStan level max / Psalm | `phpunit --order-by=random` | `spatie/phpunit-snapshot-assertions` | `Eris` | `Infection` |
| **Dart / Flutter** | `dart analyze --fatal-infos` | `dart test --test-randomize-ordering-seed` | `matchesGoldenFile` | `glados` | LLM Semantic Mutation |
| **Lua / Nim / Julia** | `lua-language-server` / `nim check` / JET.jl | `busted` / `nimble test` / `Pkg.test` | Canonical text/JSON diff | `Supposition.jl` / custom PRNG | LLM Semantic Mutation |
| **Solidity / Move** | `forge build --deny-warnings` / Move Prover | `forge test` / `sui move test` | Gas & state snapshots | Foundry invariant/fuzz testing | `Gambit` / `Vertigo` / LLM Semantic |
| **Ada / Fortran / Verilog / Proprietary DSL** | Strict compiler flags / lint | Custom runner emitting **TAP** or **JUnit XML** | Golden corpus + Scrubber | Seeded PRNG driver | LLM Semantic Mutation |

---

## 3. Four Universal Fallbacks for ANY Niche or Proprietary Language

When an ecosystem lacks mature third-party testing utilities, four language-independent protocols keep all five layers intact:

1. **Report Ingestion (`JUnit XML` OR `TAP`)**:
   - Almost every runner (or a 10-line wrapper script) can emit **TAP** (`ok 1 - desc` / `not ok 2 - desc`) or **JUnit XML**. Both `check_anti_cheat.py` and `quarantine_tracker.py` accept `--junit` and `--tap` natively.
2. **Custom Command Injection (`--cmd` / `.safety-net/config.json`)**:
   - `flake_gate.sh` supports `{seed}` and `{target}` placeholders in `commands.l1_flake_cmd` (e.g., `my-dsl-test --seed {seed}`), running 100 iterations automatically without knowing your language.
3. **External Call-Graph Import (`--edges JSON` or `--dot Graphviz`)**:
   - Even if your language has unusual syntax, feed `ast_dag_planner.py` a simple `{"caller": ["callee"]}` JSON or Graphviz `.dot` file (from `cflow`, `doxygen`, `mix xref`, `goda`, `tree-sitter`, or a 15-line custom parser), OR add `rules.custom_fn_def_patterns` in `.safety-net/config.json`.
4. **Dual-Agent LLM Semantic Mutation (Meta ACH Fallback)**:
   - When `mutation_diff.sh` detects no native mutation engine for your language, it activates the **Meta ACH Semantic Mutation Protocol**: an adversarial Fault-Generator Agent injects >=10 realistic semantic bugs into the changed diff hunks, filters equivalent mutants, and runs `commands.l1_test` to measure kill rate `>= 80%`. This works on **every programming language without exception**.
