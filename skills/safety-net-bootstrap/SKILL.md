---
name: safety-net-bootstrap
description: >-
  Audit a repository's automated verification maturity and bootstrap the 5-layer
  testing safety net (L0-L4) for ANY programming language (including Tier-1 Go,
  Rust, TypeScript, C, C++, Python and niche/custom languages like Zig, Elixir,
  Gleam, Haskell, OCaml, Swift, Kotlin, Ruby, PHP, Solidity, or DSLs). Always
  respects the user's language, build tool, and test runner conventions first via
  .safety-net/config.json. Do not use for writing individual feature tests (use
  spec-blind-testing) or debugging a single flaky test (use mutation-and-flake-audit).
---

# Safety Net Bootstrap & Maturity Audit

Assess a codebase's current verification posture and generate a phased, high-ROI adoption plan plus `.safety-net/config.json`, L0, CI, and Hook scaffolding tailored to the user's stack and habits.

## Step 1: Respect User Conventions & Classify Repository Profile

**User habits always come first**: detect existing tools or ask the user what language, build system (`just`, `make`, `bazel`, `nix`, `cargo`, `zig`, `mix`, `dune`, `gradle`, etc.), and test runner they prefer—never force a framework migration unless asked.

Inspect the repository root, build files, test layout, and git history to determine:

1. **Languages & Toolchain**: Detect primary/secondary languages (Tier-1 presets: Go/Rust/TS/C/C++/Python; Tier-2 & niche languages: Zig, Elixir, Gleam, Haskell, OCaml, Swift, JVM, .NET, Ruby, PHP, Dart, Lua, Nim, Julia, Solidity, Move, Ada, Verilog, or custom DSLs). See [04-universal-language-adapters.md](../../references/04-universal-language-adapters.md) for extended mappings & zero-tooling fallbacks.
2. **Lifecycle type**:
   - **Greenfield** (new repo or <30% core implemented): apply the 5-step native loop.
   - **Brownfield** (existing production codebase, legacy modules, or hardware-coupled code): apply the 6-step incremental replacement loop.
3. **System archetype**: Backend/Microservice, Web/Desktop App, Engine/Parser/Library, or Embedded/Edge/IoT. Consult [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md).

## Step 2: Audit L0–L4 Coverage & Guardrails

Produce a concise gap table checking:

| Layer | Check | Red Flag |
| :--- | :--- | :--- |
| **L0 Static** | Strict compiler/linter flags enabled? | `any`, `.unwrap()`, missing `-Werror` / `pyright --strict` / `golangci-lint` |
| **L1 Hermetic** | Full in-memory run time & determinism? | `>15s`, network/DB calls, `sleep`, shared `/tmp`, flakiness |
| **L2 Seam & Contract** | Schema/CDC & real adapter tests? | Mismatched mocks across services, no Testcontainers/HAL contract |
| **L3 E2E & Golden** | 15–30 critical E2E paths or Golden Corpus? | Inverted pyramid (>15% E2E) or zero outer regression net |
| **L4 PBT & DST** | Invariant fuzzing / deterministic sim on core? | Parser/billing/sync engines tested only by static examples |
| **Anti-Cheat** | Hook protection + diff mutation + flake gate? | Agent freely edits tests; coverage-only KPI without mutation score |

## Step 3: Commit to the 3-Phase Rollout Order

Never try to build all five layers simultaneously. Present and scaffold in ROI order:

1. **Week 1 — Outer Ring & Static Lock (`L0 + L3`)**:
   - Tighten L0 config using templates in [templates/l0/](../../templates/l0/).
   - Put up the outer L3 safety ring: 10–20 critical-path E2E journeys (greenfield) OR a Golden Master corpus on untouched legacy black-boxes (brownfield).
   - Enable `PreToolUse` test-protection hook (`force_ask` default) and branch protection.
2. **Weeks 2–4 — Fast Inner Mesh (`L1 + L2 + Anti-Cheat`)**:
   - Carve pure business logic into `Functional Core, Imperative Shell` (85%–95% pure core, 5%–15% thin I/O shell).
   - Wire fast L1 runners (`go test -race`, `cargo nextest`, `vitest`, `pytest --disable-socket`, `ctest`).
   - Add L2 schema codegen/Pact/Testcontainers, CI anti-cheat ([check_anti_cheat.py](../../scripts/check_anti_cheat.py)), 100x flake gate ([flake_gate.sh](../../scripts/flake_gate.sh)), and diff mutation gate ([mutation_diff.sh](../../scripts/mutation_diff.sh) `>= 80%`).
3. **Month 2+ — Deep Hardening (`L4 + Held-Out + Shadow`)**:
   - Add PBT on parsers, pricing, state reducers, and ported modules.
   - Add DST on sync, consensus, offline-first, and weak-network kernels.
   - Establish the external 15% held-out verification suite ([templates/heldout/](../../templates/heldout/)).

## Step 4: Scaffold `.safety-net/config.json` & Verify

1. Generate `.safety-net/config.json` with [init_config.py](../../scripts/init_config.py) matching the user's exact commands, test globs, and custom patterns (`python3 <plugin>/scripts/init_config.py --repo . --lang <detected_or_custom>`).
2. Copy matching language templates from `templates/l0/` (when applicable) and CI workflow from [github-safety-net.yml](../../templates/ci/github-safety-net.yml) only with user confirmation if overwriting existing configs.
3. Keep default mode `impl` (`force_ask` human approval on test edits), or let the user toggle via `./scripts/mode_switch.sh`.
4. Run the user's L0 check + existing L1 test runner + `python3 <plugin>/scripts/check_anti_cheat.py --scan-only` to establish the baseline test count and verify zero broken tooling.

## References

- Universal & Niche Language Adapters: [04-universal-language-adapters.md](../../references/04-universal-language-adapters.md)
- Strategy, Beyoncé Rule & KPIs: [00-principles-and-metrics.md](../../references/00-principles-and-metrics.md)
- Detailed L0–L4 Architecture: [01-five-layers-architecture.md](../../references/01-five-layers-architecture.md)
- System Archetypes & Red-Team Patches: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
