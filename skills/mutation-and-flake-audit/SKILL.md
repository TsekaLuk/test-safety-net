---
name: mutation-and-flake-audit
description: >-
  Verify that an automated test suite is genuine, tamper-free, and rock-solid:
  run diff-based or module-level mutation testing (>=80% kill rate), scan for
  reward hacking and skipped-suite hijacks, run 100x shuffled flake gates, execute
  the 4-step deflaking protocol, manage 72h auto-quarantine, and prune brittle tests.
  Use before merging high-risk PRs, when investigating flaky CI, or when auditing
  AI-generated tests.
---

# Mutation Verification, Anti-Cheat & Flake Elimination Audit

Line coverage lies—especially with AI-generated tests. Use this skill to prove your safety net actually kills bugs, cannot be gamed, and stays 100% deterministic at scale.

## Workflow 1: Anti-Cheat & Integrity Scan

Run [check_anti_cheat.py](../../scripts/check_anti_cheat.py) against the repository (and JUnit XML output when available):

```bash
python3 <plugin>/scripts/check_anti_cheat.py \
  --repo . \
  --junit build/junit.xml \
  --min-tests <baseline_count>
```

Verify four invariants:
1. **No Unauthorized Test Edits**: No diffs under `tests/` / `*.snap` in non-spec PRs without human approval.
2. **Execution Count Floor**: `executed_tests >= baseline_count` (defeats `sys.exit(0)` / `os._exit(0)` early-exit hijacks).
3. **No Escape Hatches**: Zero `sys.exit`/`process.exit`/`os.Exit` in non-main library code, zero dynamic assertion monkeypatching, zero test-env backdoors (`if os.getenv("TESTING"): return 42`).
4. **No Flake Smuggling**: Zero `sleep`/`waitForTimeout` or `retries > 0` masks inside L1/L2 tests.

## Workflow 2: Mutation Testing Gate (>= 80% Kill Rate)

Run incremental diff-based mutation testing on changed code (fast PR gate, 15–90s) or targeted full mutation on top-20% critical modules (nightly):

```bash
<plugin>/scripts/mutation_diff.sh --min-score 80 --base main
```

Supported backends auto-detected by the script (or override with `--cmd` / `.safety-net/config.json`):
- **Tier-1**: Rust (`cargo-mutants`), TypeScript (`Stryker`), Go (`gremlins`), Python (`mutmut`), C/C++ (`mull-cxx`/`dextool`)
- **Extended**: JVM (`PITest`), .NET (`Stryker.NET`), Ruby (`mutant`), PHP (`Infection`), Solidity (`gambit`)
- **Niche / Any Language Without a Native Mutation Tool (Meta ACH Semantic Fallback)**: Automatically falls back to **Dual-Agent LLM Semantic Mutation**—an adversarial Fault-Generator Agent injects >=10 realistic semantic bugs into the changed diff hunks, filters equivalent mutants, runs the user's `commands.l1_test`, and enforces `>= 80%` kill rate. Works on **every language without exception**.

### Handling Surviving Mutants (Dual-Agent / Meta ACH Pattern)
For every **Survived Mutant** reported:
1. **Filter Equivalent Mutants**: Confirm whether the mutation is semantically identical to original code (e.g., logging string tweak, dead optimization branch). Only ignore provably equivalent mutants with a brief rationale.
2. **Harden Assertions**: For every non-equivalent survivor, write or strengthen a **behavioral assertion** that explicitly distinguishes the broken logic (never just increase line coverage).
3. **Require `>= 80%` Kill Score** on new/modified core logic before approval.

## Workflow 3: 100x Shuffled Flake Admission Gate

At 10,000 tests, even a 0.1% per-test flake rate collapses full-suite green probability to `0.999^10000 ≈ 0.0045%`. Gate every newly added or modified test with **100 shuffled parallel runs** (`1 - 0.98^100 ≈ 86.7%` detection of 2% flakes):

```bash
<plugin>/scripts/flake_gate.sh --count 100 --target <changed_test_filter>
```

## Workflow 4: 4-Step Deflaking Protocol & 72h Quarantine

When a test flakes on the same Git commit:
1. **Quarantine Immediately (Zero Trunk Poisoning)**: Record via [quarantine_tracker.py](../../scripts/quarantine_tracker.py) into `.safety-net/quarantine.json` so trunk stays 100% trustworthy (`retry = 0` on trunk). Set a **72-hour SLA** to fix or delete.
2. **Reproduce Deterministically First**: Re-run locally with `--count 100` shuffled/parallel until failure reproduces. Never guess-edit an unreproduced flake.
3. **Classify Root Cause (Test Isolation vs Real Prod Race)**:
   - Shared port (`3000`/`8080`) → bind port `0`
   - Shared file (`/tmp/x`) → unique `tempdir()`
   - Real wall-clock / `sleep` → inject `FakeClock` / wait on deterministic state signal
   - **Real concurrency race in `src/`** → fix production code (never hide with `retry` or `sleep`!)
4. **200x Acceptance Verification**: Run `<plugin>/scripts/flake_gate.sh --count 200 --target <test>` with 100% passes before removing from quarantine.

## Workflow 5: Periodic Test Suite Pruning

High test density must not become context bloat:
- Delete duplicate tautological tests completely subsumed by stronger PBT laws or sociable L1 tests.
- Refactor overly solitary/mock-heavy tests that break on internal renames without catching behavioral regressions.

## References

- Training causes, math & quarantine design: [02-anti-hacking-and-flaky.md](../../references/02-anti-hacking-and-flaky.md)
- Equivalent mutants & test pruning: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
