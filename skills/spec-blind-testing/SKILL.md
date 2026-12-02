---
name: spec-blind-testing
description: >-
  Author high-signal L0 types, L1 hermetic small tests, and L2 seam/contract tests
  from specifications and public signatures WITHOUT anchoring on implementation bugs.
  Use when designing tests for a new feature, defining module contracts, or entering
  the Test-Author (Spec) seat before implementation begins. Do not use to implement
  production code under locked tests (use locked-impl-and-bug-ratchet).
---

# Spec-Blind Test Authoring (L0 + L1 + L2)

Act as an independent **Test Designer** to prevent *Oracle Contamination* (copying buggy implementation outputs into assertions). Write tests purely from business specifications and interface signatures before production logic is written or read.

## Preconditions

- Confirm whether the human has switched to `spec` mode (or is ready to approve test writes via `force_ask`).
- Do **not** read existing buggy implementation internals when authoring spec-driven assertions; rely on the requirement spec, domain invariants, and public type signatures / OpenAPI / Protobuf contracts.

## Step 1: Lock L0 Types Before Writing Assertions

Eliminate invalid states structurally first using the idioms of the user's chosen language:
1. Replace primitive obsessions with distinct domain types (e.g., `Cents` vs `Yuan`, `UserId` vs `OrderId`) and sum types / tagged unions for state machines:
   - **Go / Rust / TS / Python / C / C++**: typed aliases/structs, Rust Newtypes & `enum`, TS Branded types & `Zod`, Python `NewType`/`Pydantic`/`pyright`, C++ `enum class`/`std::variant`.
   - **Niche & Functional Languages** (Zig, Haskell, OCaml, Gleam, Elixir, Swift, Kotlin, Scala, F#, Solidity, Ada, etc.): use native algebraic data types, tagged unions, opaque types, `@type`/Dialyzer specs, or compile-time assertions—always following the repository's idiomatic conventions (see [04-universal-language-adapters.md](../../references/04-universal-language-adapters.md)).
2. Ensure untrusted external input is parsed once at the boundary (*Parse, Don't Validate*).

## Step 2: Design L1 Pure-Memory Hermetic Tests (4-Quadrant Targets)

Isolate all 4 entropy sources (**clock, RNG, network, disk/DB**) as explicit parameters or thin interfaces (`Functional Core, Imperative Shell` / `Sans-I/O`). Keep L1 tests **sociable across pure domain modules** (test public behavior, never private internals, **zero mocks of the core unit under test**).

For every public behavior, cover all **4 Quadrants**:
1. **Happy Path**: Realistic representative inputs with exact value assertions (never `res != null` or `len >= 0`).
2. **Zero / Empty / Degenerate**: `""`, `[]`, `{}`, `0`, `-1`, single-element collections, Unicode/whitespace.
3. **Threshold Neighborhoods**: For any boundary `N` (e.g., discount threshold `100`, max length `255`), always test **`N - 1`, `N`, `N + 1`** to catch `>` vs `>=` off-by-one bugs.
4. **Explicit Error Paths**: Malformed inputs, violated preconditions, expired timestamps, overflow/underflow — assert the exact error type/code, not merely "throws".

### L1 Redlines
- Forbidden: real network calls, shared external DBs, `sleep`/`waitForTimeout`, real wall-clock (`time.Now()`/`Date.now()`), fixed ports, shared `/tmp` files.
- Target speed: full L1 suite in **1–15 seconds** across CPU cores.

## Step 3: Add L2 Seam & Contract Tests (For the 5%–15% Shell)

Cover what L1 intentionally excludes:
1. **Schema / Codegen First**: Prefer single-source-of-truth codegen (`buf`/Protobuf, OpenAPI, `specta`/`ts-rs`) so cross-boundary drift fails at L0.
2. **Real Adapter Contracts**: Run the exact same repository/storage contract suite against BOTH the in-memory fake (used in L1) and the real engine via ephemeral `Testcontainers` (Postgres/Redis/Kafka) — testing real SQL dialects, unique constraints, transactions, and rollbacks.
3. **Consumer-Driven Contracts (CDC)**: For cross-team services or HAL boundaries, generate Pact/recorded wire fixtures verified independently in provider CI.

## Step 4: Verify Expected Red Light & Zero Flakiness

1. Run the newly written tests against stubbed/unimplemented signatures and confirm they **fail for the right semantic reason** (not syntax or harness setup errors).
2. Once implementation exists, run the 100x shuffled flake gate ([flake_gate.sh](../../scripts/flake_gate.sh)) on all new tests before handoff.
3. Hand off to implementation with tests locked (`./scripts/mode_switch.sh impl` or `strict`).

## References

- L0–L2 design details: [01-five-layers-architecture.md](../../references/01-five-layers-architecture.md)
- Preventing tautological tests: [02-anti-hacking-and-flaky.md](../../references/02-anti-hacking-and-flaky.md)
