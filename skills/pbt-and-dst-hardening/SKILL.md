---
name: pbt-and-dst-hardening
description: >-
  Design and implement L4 deep verification: Property-Based Testing (PBT) with
  automatic shrinking and Deterministic Simulation Testing (DST) with single-thread
  virtual time and single-seed fault injection for ANY programming language
  (including mainstream, functional, systems, and niche languages). Use for
  parsers, serializers, pricing/ledger engines, state reducers, sync protocols,
  distributed systems, or weak-network/power-loss resilience.
---

# L4 Deep Verification: Property-Based Testing (PBT) & Deterministic Simulation (DST)

Layers L0–L3 verify inputs and environments you *thought of*. Layer L4 hunts the last 1% of catastrophic defects: **weird input combinations** (PBT) and **rare concurrency / network / crash / calendar Heisenbugs** (DST).

## Part A: Property-Based Testing (PBT)

Prioritize high-leverage targets: **parsers/serializers, pricing & allocation ledgers, tree/editor state mergers, cryptographic/compression codecs, and rewritten legacy modules**.

### Step 1: Select Universal Invariants (4 Core Laws)
Do not test single examples; assert laws that must hold across thousands of generated inputs:
1. **Round-Trip Law**: `decode(encode(x)) == x`, `parse(format(ast)) == ast`, `deserialize(serialize(x)) == x`.
2. **Idempotence Law**: `f(f(x)) == f(x)` (deduplication, formatting, retry handlers, sync reconciliation).
3. **Conservation / Structural Invariants**: Total ledger sum unchanged across splits/transfers; tree node count conserved & acyclic after move; balances never negative; sorted output preserves multiset + monotonicity.
4. **Differential Oracle Law**: Compare fast/new implementation against a tiny, slow, obviously-correct reference model (or legacy function): `fast_new(x) == simple_oracle(x)`.
5. **No-Panic Floor**: Arbitrary malformed bytes/Unicode (zero-width chars, nested delimiters, `NaN`, leap day `2024-02-29`, year `2038`) may return a clean `Err`, never panic, hang, or OOM.

### Step 2: Implement Generators, Shrinking & Regression Persistence

| Language | Recommended Tooling | Regression Persistence |
| :--- | :--- | :--- |
| **Go** | `pgregory.net/rapid` (+ `go test -fuzz`) | `testdata/fuzz/` corpus files |
| **Rust** | `proptest` (+ `cargo-fuzz`) | `.proptest-regressions` (commit to Git!) |
| **TypeScript** | `fast-check` (incl. `fc.commands` stateful model) | Record failing `{ seed, path }` as permanent unit test |
| **Python** | `Hypothesis` (+ `Schemathesis` for OpenAPI/GraphQL) | `.hypothesis/examples` + `@example(...)` decorator |
| **C / C++** | `RapidCheck` + `libFuzzer` (with ASan/UBSan) | Checked-in `fuzz_corpus/` crash inputs |
| **Other / Niche Languages** | Native PBT (`QuickCheck`, `Hedgehog`, `StreamData`, `qcheck`, `jqwik`, `FsCheck`, `SwiftCheck`, `std.testing.fuzz`, Foundry fuzz) OR a 30-line seeded PRNG driver | Persist minimal failing seed/input fixture in Git |

*(See [04-universal-language-adapters.md](../../references/04-universal-language-adapters.md) for full niche-language tooling.)*

- Run **256–1,000 samples** in fast PR checks; run **10,000–100,000+ samples** in nightly CI (`03:00` schedule).
- When a shrunk minimal counterexample is found, **always persist it** into the permanent regression suite (Bug Ratchet).

## Part B: Deterministic Simulation Testing (DST)

Apply selectively to the **top ~5% mission-critical stateful cores**: multi-device sync, offline conflict resolution, consensus/storage engines, retry/reconnect protocols, and edge/IoT fleet coordination.

### Step 1: Abstract Non-Determinism Behind a Single Seed
Put all simulated nodes, clients, network links, disks, and timers inside a **single-threaded discrete event loop** driven by one `uint64` PRNG `SEED`:
1. **Virtual Clock**: Intercept every timer/`sleep`. Fast-forward idle gaps instantly so 3 months of reconnect backoff, leap years, or token expiration run in milliseconds.
2. **Simulated Faulty Network**: Inject packet drops, reordering, duplication, asymmetric partitions, and variable latency deterministically from `SEED`.
3. **Simulated Faulty Disk / Crash**: Inject torn writes (half-written file/page), dropped un-fsynced buffers, and sudden process kills + restarts.

### Step 2: Assert Both `Always` AND `Sometimes` Properties
Following FoundationDB / TigerBeetle VOPR / Antithesis principles:
- **Safety (`Always`)**: Committed data is never lost or corrupted; no double-spend; invariants hold after every step.
- **Liveness (`Always Eventually`)**: After fault storms subside, all replicas converge to identical state.
- **Reachability (`Sometimes`)**: Assert that rare fault recovery paths *actually executed* across the simulation batch (e.g., leader failover or torn-write recovery succeeded at least once), preventing silent vacuous passes.

### Step 3: Split Fast Gate vs Nightly Exploration
- **PR Gate (2–5s)**: Replay a pinned list of 20–50 historical high-risk `SEED` values.
- **Nightly Exploration (`03:00`)**: Sweep 10,000–100,000 fresh random `SEED`s across CPU cores. Any failing `SEED` is logged as an integer so any engineer or Agent reproduces the exact microsecond interleaving locally with `SEED=<id>`.
- **Rust shortcut**: Leverage Tokio `turmoil` or `madsim` before writing a custom simulator.

## References

- PBT & DST foundations: [01-five-layers-architecture.md](../../references/01-five-layers-architecture.md)
- Separating L1 vs L4 for IoT / large-scale sims: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
