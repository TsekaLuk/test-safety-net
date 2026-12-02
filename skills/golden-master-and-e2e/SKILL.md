---
name: golden-master-and-e2e
description: >-
  Build the L3 outer safety ring: 6-step Golden Master (Characterization / Approval)
  regression harnesses for opaque legacy modules or complex engines, and lean
  critical-path E2E suites (<=5% quota) with Playwright/Testcontainers. Use when
  locking down undocumented behavior before refactoring or creating end-to-end user
  journey smoke gates.
---

# L3 Outer Safety Ring: Golden Master & Critical-Path E2E

Guard integration glue, build packaging, and opaque legacy engines with two complementary outer nets: **Golden Master (static behavior lock)** and **Critical-Path E2E (live user flow lock)**.

## Part A: 6-Step Golden Master (Characterization / Approval Testing)

Use when wrapping an undocumented legacy function, parser, billing engine, renderer, or exporter before refactoring or cross-language porting:

1. **Locate the Outermost Deterministic Seam**: Find the cleanest black-box boundary (CLI command, pure transform function, HTTP endpoint, or state-machine step) without trying to rewrite internal spaghetti first.
2. **Assemble a High-Coverage Corpus (`tests/golden_corpus/`)**: Combine anonymized production samples (100–10,000 cases) with combinatorial edge inputs covering real historical defects and complex nested structures.
3. **Write a Canonical Scrubber / Normalizer (Critical!)**: Before recording baselines, normalize all non-deterministic fields so snapshots never flap:
   - Replace wall-clock timestamps, UUIDs, request IDs, memory addresses, and absolute machine paths with deterministic placeholders (`<TIMESTAMP>`, `<UUID>`).
   - Sort unordered JSON/map keys and normalize floating-point rounding tolerance.
   - Prefer **Canonical Semantic Snapshots** (normalized AST, Markdown/HTML structure, structured ledger JSON) over raw pixel screenshots or noisy logs.
4. **Freeze Baseline & Lock Read-Only**: Run the harness on the **untouched legacy code** to generate `.snap` / `.approved.*` artifacts, commit to Git, and lock under `impl` (`force_ask`) or `strict` (`deny`).
5. **Maintain an Explicit Deviation Ledger**: Golden Masters capture *actual* behavior, including historical bugs (*Bug-for-Bug risk*). Create `tests/golden_corpus/DEVIATIONS.md` separating:
   - *Preserved Quirks* (must remain compatible for downstream callers)
   - *Approved Bug Fixes* (intentional baseline updates signed off by a human)
6. **Forbid Automatic Snapshot Updates by Agents**: Never run `--update-snapshots`, `-u`, `INSTA_UPDATE=always`, or `UPDATE_GOLDEN=1` inside an implementation/refactoring loop. Only humans review and accept snapshot diffs.

### Recommended L3 Snapshot Libraries
- **Go**: `goldie`, `go-snaps`, `approvals`
- **Rust**: `insta` (built-in redactions + `cargo insta review`)
- **TypeScript**: `Vitest` `toMatchFileSnapshot`
- **Python**: `syrupy` / `approvaltests`
- **C / C++**: `ApprovalTests.cpp` or a thin corpus runner diffing canonical JSON/text output

## Part B: Lean Critical-Path E2E (Strict 5% Quota)

Follow *Testing Trophy* and Google's E2E discipline — keep E2E strictly to **10–30 mission-critical journeys (~5% of total tests)**:

1. **Scope Strictly to Business-Critical Journeys**: Signup/Auth, core transaction/save-reopen roundtrip, checkout/dispatch, permissions boundary. Never use E2E to test form-validation permutations (push those down to L1).
2. **Isolate Environment Per Run**: Spin up ephemeral DB/Cache/MQ via `Testcontainers` or disposable Docker Compose stacks. Never share mutable staging databases across parallel CI runs.
3. **Eliminate Repetitive UI Setup (API Seeding)**: Seed auth sessions, fixtures, and initial records via backend API or DB helpers; use the browser/client only for the target journey.
4. **Resilient Semantic Locators & Zero Sleeps**:
   - Use **Playwright** with `getByRole`, `getByLabel`, `getByText`, or explicit `data-testid`.
   - Rely on built-in auto-waiting/assertions; strictly ban `waitForTimeout` / `sleep`.
5. **Mock Uncontrollable External SaaS**: Replace third-party payment/SMS/webhook APIs with local mock servers (WireMock / MSW) or lightweight Digital Twins.
6. **Always Export Failure Trace Artifacts**: Configure Playwright `trace: 'retain-on-failure'` (DOM snapshots + network + console logs) so Agents can diagnose broken glue layers in seconds.

## References

- L3 canonical snapshots & E2E details: [01-five-layers-architecture.md](../../references/01-five-layers-architecture.md)
- Oracle paradox & Deviation Ledger: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
