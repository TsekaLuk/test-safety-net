# Red-Team Blind Spots, Engineering Patches & System Archetype Playbooks

Even a well-built 5-layer safety net has predictable failure modes when deployed across real organizations. Apply these 8 adversarial patches and archetype-specific weightings.

## 1. Eight Adversarial Blind Spots & Anti-Fragile Patches

| # | Blind Spot | Failure Mode | Required Patch |
| :--- | :--- | :--- | :--- |
| **1** | **Oracle Paradox & Bug-for-Bug Lock-In** | Tests prove code matches *tests*, not *user intent*. Golden Masters permanently cement historical legacy bugs. | Mandatory human review of compact **Spec / Invariant docs** (instead of 10k-line diffs) + **Explicit Deviation Ledger (`DEVIATIONS.md`)** separating preserved quirks from approved bug fixes. |
| **2** | **Test Fragility & Context Bloat** | Chasing `1:1` LOC blindly produces brittle mock-heavy tests that break on internal refactors and bloat Agent context windows. | Test **public behavioral boundaries (Sociable)**, never private internals; track **Mutation Score** over LOC ratio; schedule periodic **Test Suite Pruning**. |
| **3** | **Visible Read-Only Tests Still Leak** | Even when `tests/` cannot be edited, Agents can still read them and overfit/hardcode edge cases (Goodhart's Law). | Combine PreToolUse write guard with **15% external Held-Out suites** and **CI-generated random L4 seeds**. |
| **4** | **Read-Only Lock Blocking Valid Spec Changes** | Rigid locks stall legitimate requirement updates or push teams to disable hooks globally. | Explicit **Mode A (Impl/Refactor: locked)** vs **Mode B (Feature/Spec Change: Stage 1 human-approved Spec/Test PR → Stage 2 locked Impl PR)** + `force_ask` default approval. |
| **5** | **Hidden Non-AST Dependencies** | Static AST call graphs miss circular recursion (SCC), reflection/callbacks, macros, globals, DB tables/triggers, Redis keys, and MQ topics. | Run **Tarjan SCC condensation** (co-translate cycles or break via seam) + fuse static AST graphs with **dynamic runtime traces / DB query logs**. |
| **6** | **Shadow Mode Write Side Effects & State Drift** | Dual-running write endpoints double-charges users or diverges after the first subtle state mismatch. | Intercept writes at the 5% shell via a **Side-Effect Sink** (diff intended payloads, never double-execute external effects); use **Diffy 3-replica denoising** + periodic shadow-DB snapshot resyncs. |
| **7** | **Non-Functional Blind Spots** | L0–L4 functional tests can be 100% green while shipping SQL injection, IDOR, `O(N^2)` slowdowns, memory leaks, or broken hardware timing. | Run parallel **Non-Functional Guardrails**: SAST (`Semgrep`/`CodeQL`), SCA (`cargo audit`/`govulncheck`/`osv-scanner`), Continuous Benchmarks (`Criterion`/`go test -bench`/`vitest bench`), and OpenTelemetry observability. |
| **8** | **Token Burn & Infinite Retry Loops** | Unbounded multi-agent self-repair loops burn budgets on mis-specified problems or impossible refactors. | Enforce a **3–5 attempt Circuit Breaker** (escalate to Planner/human), use **Tiered Model Routing** (frontier model for planning/debugging, fast model for bulk leaf work), and apply **80/20 hotspot prioritization**. |

## 2. System Archetype Playbooks (6-Language Generalization)

### A. Backend Services & Microservices (Go / Rust / TypeScript / Python)
- **Primary Weight**: Strong L1 domain core + **L2 Contracts (OpenAPI / Protobuf+Buf / Pact / Testcontainers)** + Shadow Mode (`Scientist` / `Diffy`).
- **Key Guardrail**: Always run identical repository contract suites against both in-memory L1 fakes and real containerized Postgres/Redis; protect stateful shadow writes with a Side-Effect Sink.

### B. Web Frontend & Desktop Applications (TypeScript / Rust+Tauri / C++)
- **Primary Weight**: L0 strict types + single-source schema codegen (`specta`/`ts-rs`/OpenAPI) + pure-memory L1 store/layout/indexing engines + lean L3 Playwright journeys (10–25 flows) + L4 `fast-check` stateful Undo/Redo invariants.
- **Key Guardrail**: Never use fragile CSS/XPath selectors or `waitForTimeout`; enable Playwright Trace Viewer on failure; run separate benchmarks for large-document/rendering latency.

### C. Compilers, Parsers, Codecs & Core Engines (Rust / C / C++ / Go)
- **Primary Weight**: Maximum L0 (strict warnings + C/C++ ASan/UBSan/TSan) + 95% pure-memory L1 + Conformance Suites / byte-exact Golden Master + **heavy L4 PBT & Fuzzing (`proptest`, `cargo-fuzz`, `libFuzzer`, `RapidCheck`, `go test -fuzz`)**.
- **Key Guardrail**: Ideal target for multi-agent racing on measurable metrics (throughput, RAM, compression ratio) because correctness is objectively gated by conformance + PBT.

### D. Embedded, Edge Clients & IoT Fleets (C / C++ / Rust / Go)
- **Primary Weight**: Carve **HAL (Hardware Abstraction Layer)** via Link/Object Seams so protocol parsers, state machines, and aggregation engines run in host PC RAM at L1 speed (`<15s`), reserving real hardware-in-the-loop (HIL) benches for ~5% pre-release checks.
- **Critical L1 vs L4 Separation**: Never put 10,000-device load simulations into L1 (destroys fast feedback). Keep 1–10 device protocol & aggregation logic in L1 (`<10s`), and push 10,000-device fleet chaos / power-loss / weak-network simulation to **L4 nightly DST**.
- **Deployment Prerequisite**: Establish **modular, targeted-canary, rollback-safe OTA** so edge software can safely validate real-world physical variance (drivers, codecs, peripherals) on a small cohort before fleet rollout.
