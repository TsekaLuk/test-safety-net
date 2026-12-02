# Five-Layer Testing Architecture (L0–L4) & Six-Language Stack

Software defects inhabit five distinct layers. Asking one layer to catch defects belonging to another either misses cross-boundary failures or destroys feedback velocity.

## 1. Global Allocation & Latency Budgets

| Layer | Target Share | Target Latency | Isolation Requirement | Primary Defect Class Caught |
| :--- | ---: | ---: | :--- | :--- |
| **L0 Static Types & Lint** | 100% of code | `0–5s` (compile/save) | Pure static analysis | Null deref, swapped args, missing enum branches, data races |
| **L1 Hermetic Small Tests** | 70%–80% | `1–15s` (10k+ cases) | Pure RAM, no net/DB/clock/sleep | Algorithm bugs, domain rules, boundary off-by-one |
| **L2 Seams & Contracts** | 15%–20% | `10–60s` | Ephemeral local container / schema / wire fixture | Cross-module unit mismatch (yuan vs cents), real SQL/lock quirks, HAL mismatch |
| **L3 Critical E2E & Golden Master** | ~5% | `1–5 min` | Full integrated runtime / canonical corpus | Broken wiring/bundling/routing, opaque legacy engine regressions |
| **L4 PBT & Deterministic Sim** | Core engines | `2–5s` (PR seeds) / Nightly `100k+` | Random shrinking / single-thread virtual sandbox | Unknown weird input combos, weak-network/power-loss/leap-year Heisenbugs |

## 2. Layer-by-Layer CS Foundations & Execution Rules

### L0: Static Type Guardrails
- **Make Illegal States Unrepresentable** (Yaron Minsky): Replace multi-boolean flags (`isPaid`, `txId?`) with algebraic sum types (`Unpaid(amount) | Paid(amount, txId)`).
- **Parse, Don't Validate** (Alexis King): Parse untrusted raw input once at the edge (`Zod`, `serde`, `Pydantic`, typed Go/C++ decoders) into domain-restricted types (`PositiveCents`, `VerifiedEmail`).
- **Newtypes / Branded Types**: Prevent same-primitive argument swaps (`UserId` vs `OrderId`, `Cents` vs `Yuan`).
- **Exhaustiveness & Memory Safety**: Compiler checks every `match`/`switch` branch; Rust borrow checker / C++ sanitizers eliminate memory hazards statically or deterministically.

### L1: Hermetic Small Tests (Google Small + Sociable Classicist)
- **Not Mock-Heavy Solitary Tests**: Allow pure domain modules to call real collaborators in memory (*Sociable*), so editing module A immediately breaks affected assertions in module B.
- **Strip All 4 Entropy Sources (`y = f(x)`)**:
  1. System wall-clock → inject `Clock`
  2. Global RNG → inject seeded `Rng`
  3. External network → inject thin transport/gateway interface
  4. Persistent disk/DB → inject in-memory fake (or ephemeral `:memory:` DB)
- **4-Quadrant Test Design**: Happy Path (exact assertions) · Zero/Empty/Degenerate · Threshold Neighborhood (`N-1`, `N`, `N+1`) · Explicit Error Path (exact error type/code).
- **Lock-Free Multi-Core Parallelism**: Because each case uses private memory with zero shared ports/files, 16–64 cores execute 10,000+ tests in seconds.

### L2: Module Seams & Contract Testing
- **Seams** (Michael Feathers): Object Seam (interface DI), Link Seam (build/link substitution), Preprocessor Seam (last resort for legacy C/C++).
- **Single-Source Codegen First**: Generate cross-boundary types from one schema (`Protobuf + Buf`, `OpenAPI 3.1`, Rust↔TS `specta`/`ts-rs`) so mismatches break at L0.
- **Dual-Adapter Contract Tests**: Run the exact same repository contract test suite against both L1 in-memory fakes and real `Testcontainers` engines (PostgreSQL, Redis, Kafka) to prevent mock drift.
- **Consumer-Driven Contracts (CDC)**: Consumers record real expectations (`Pact` or recorded wire corpora); providers verify them independently in CI.

### L3: Critical-Path E2E & Golden Master
- **Black-Box Trace Equivalence**: Treat complex legacy modules as `Output = System(InitState, ActionSequence)`.
- **Canonical Semantic Snapshots**: Scrub timestamps, UUIDs, random IDs, host paths, and map key ordering before diffing normalized AST/JSON/ledger outputs.
- **Strict 5% E2E Discipline**: 10–30 mission-critical journeys only; API-seed auth/data; semantic locators (`getByRole`/`getByLabel`); always archive Playwright Trace Viewer bundles on failure.

### L4: Property-Based Testing (PBT) & Deterministic Simulation (DST)
- **PBT 4 Universal Laws**: Round-Trip (`decode(encode(x)) == x`), Idempotence (`f(f(x)) == f(x)`), Conservation/Invariants, and Differential Oracle (`new(x) == slow_simple(x)`).
- **Shrinking**: Automatic binary reduction turns a 5,000-char random crash into a 3-char minimal counterexample; commit shrunk counterexamples permanently.
- **DST 3 Pillars** (FoundationDB / TigerBeetle VOPR / Antithesis):
  1. Single-threaded discrete event loop (eliminates OS thread scheduling noise)
  2. Virtual clock fast-forwarding (months of retries & leap dates in seconds)
  3. Single `uint64` PRNG `SEED` controlling all drops, delays, partitions, and torn disk writes → 100% local replay of any nightly failure.
  - Assert both `Always` (Safety/Liveness) and `Sometimes` (fault-recovery paths actually fired).

## 3. Recommended 3-Phase Rollout Sequence

1. **Week 1 (`L0 + L3`)**: Lock strict compiler/lint rules + wrap the outside with 15–30 E2E journeys (greenfield) or Golden Master corpus (brownfield).
2. **Weeks 2–4 (`L1 + L2`)**: Carve Functional Core / Imperative Shell, fill L1 hermetic suite, add L2 contracts/Testcontainers, turn on diff mutation (`>= 80%`) and 100x flake admission gate.
3. **Month 2+ (`L4`)**: Add PBT to parsers/pricing/state engines and DST to sync/distributed/edge-communication kernels.
