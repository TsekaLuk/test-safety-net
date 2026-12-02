# Core Principles, Governance & Engineering Metrics

## 1. The Shift in AI-Era Software Engineering

When Coding Agents reduce the marginal cost of writing code toward zero, **verification** becomes the sole bottleneck governing sustainable delivery velocity:
- **Without an automated verification harness**: Faster generation only accelerates architectural decay and bug accumulation.
- **With a dense, deterministic verification harness**: Small teams can safely execute continuous cross-module refactoring, architectural swaps, and multi-language migrations.

### Self-Testing Code & Legacy Definition
Michael Feathers (*Working Effectively with Legacy Code*):
> Legacy code is simply **code without tests**—regardless of whether it was written five years ago or five minutes ago.

### The Beyoncé Rule (Google)
> *"If you liked it, then you should've put a test on it."*

- **Obligation**: Every behavior, implicit constraint, edge case, or cross-team contract you rely on must be pinned by an automated test.
- **Accountability**: When infrastructure or core teams refactor code and all automated CI tests pass, any downstream breakage belongs to the owner who failed to put a test on that behavior—not the engineer performing the refactor.
- **Effect in the Agent Era**: Transforms tests from a "QA nice-to-have" into the single machine-verifiable ownership contract enabling autonomous refactoring.

## 2. Industrial Reliability Benchmarks

| System Archetype | Core Codebase | Automated Test Volume | Test:Code Ratio | Operational Outcome |
| :--- | ---: | ---: | ---: | :--- |
| **SQLite** (Embedded DB gold standard) | ~155.8k LOC C | ~92.05M LOC tests (incl. TH3 fault injection) | ~590 : 1 | 3–4 core devs maintain billions of deployments; 100% MC/DC coverage |
| **High-Density AI-Native Codebase** | ~400k LOC | 10,000+ hermetic tests | ~0.8–1 : 1 | Multi-hour cross-module AI refactors pass cleanly; continuous refactoring is routine |
| **Unprotected Legacy Monolith** | Multi-million LOC | <15% coverage | <0.1 : 1 | Rampant regressions, patch-on-patch entropy, core modules untouchable |

## 3. Four Compounding Levers of a Verification Harness

1. **Real-Time Autonomous Feedback Loop (`Harness Engineering`)**: Agents work inside bounded context windows and miss distant invariants; a seconds-level full test suite gives exact failing stacks for self-repair before human review.
2. **Continuous Entropy Reversal & Next-Token Quality**: Frequent refactoring keeps modules crisp, minimal, and free of dead branches—directly improving future LLM generation quality (*Garbage in, Garbage out*).
3. **Executable Institutional Memory**: Hard-won domain quirks (device timing, regional rounding, historical edge cases) become permanent regression tests instead of living in senior engineers' heads.
4. **Architecture Backpressure**: Code that is easy to test in memory is naturally modular, pure, and cleanly separated—the exact structure where Coding Agents achieve highest reasoning accuracy.

## 4. Greenfield (5-Step) vs. Brownfield (6-Step) Adoption

### Greenfield Native Loop (0 → 1)
1. **Pure Core / Thin Shell (Week 1)**: Put 85%–95% of business complexity in pure in-memory modules; push I/O, DB, network, and UI to a 5%–15% imperative shell.
2. **Strict L0 + Fast Runner (Week 1)**: Turn on max strict compiler/linter rules and a single-command parallel L1 runner (`<15s` feedback).
3. **Separated Test-Author / Implementer Loop**: Human writes crisp spec & edge cases → Spec Agent writes tests blind to `src/` and verifies red light → tests locked (`force_ask` / `strict`) → Impl Agent iterates to green.
4. **Critical-Path E2E & Branch Protection (Weeks 2–3)**: 10–30 core journeys + hard CI merge gate.
5. **Bug Ratchet & Weekly Mutation Gate**: Every escaped bug adds `1` repro + adjacent boundary tests; core mutation kill rate `>= 80%`.

### Brownfield / Hardware-Coupled Replacement Loop
1. **Incremental Stop-Bleeding Line (Week 1)**: Leave untouched ancient files alone, but mandate tests on all new modules and `>= 1` automated repro test for every bug fix.
2. **Outer Golden Master Net (Weeks 2–4)**: Capture 1,000–10,000 anonymized real inputs/outputs around scary legacy black boxes.
3. **Carve External & HAL Seams (Months 1–2)**: Insert thin gateway/HAL interfaces at external service or hardware driver boundaries + high-fidelity in-memory fakes.
4. **Top-50 Hotspot Dual-Agent Hardening (Months 2–3)**: Rank files by `12m_bugs × 12m_churn`; pair test generation with mutation testing until kill score `>= 80%`.
5. **Piecewise Rewrite Under Dual Nets (Months 3–6)**: Rewrite or port wave-by-wave (AST-DAG + Tarjan SCC) protected by outer Golden Master + inner L1/mutation tests + Shadow Mode cutover.
6. **Role & KPI Evolution**: Shift manual QA effort toward *Harness & Simulation Engineering*.

## 5. Four Engineering KPIs That Matter

Replace LOC and raw line coverage with four verifiable metrics:
1. **Full L1 Hermetic Suite Duration** (target: seconds to low single-digit minutes)
2. **Trunk Flake Rate** (target: `~0%`, zero tolerance with auto-quarantine)
3. **Core & Diff Mutation Kill Score** (target: `>= 80%`)
4. **Repeat Production Regression Rate** (same defect class never recurs twice)
