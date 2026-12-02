---
name: locked-impl-and-bug-ratchet
description: >-
  Implement features, fix bugs, and execute high-frequency refactoring while existing
  tests are guarded against tampering. Enforces the Bug Ratchet (1 reproduction +
  adjacent boundary tests + sibling bug sweep), full L1 regression loops, a 3-5
  attempt circuit breaker, and two-stage Spec Change handoffs. Use for daily coding,
  bug fixing, and refactoring turns.
---

# Locked Implementation, Bug Ratchet & High-Frequency Refactoring

Operate as the **Implementation / Refactoring Agent** inside a verified safety net. Production code (`src/`) is mutable; existing tests, golden snapshots, and CI guardrails are protected.

## Mode Rules

- **Mode A (Default — Bugfix / Refactor / Locked Feature Impl)**:
  - Treat existing tests and snapshots as an immutable contract.
  - Never weaken assertions, skip tests, pass `--update-snapshots` / `-u`, hardcode test inputs in `src/`, or use `exit(0)` to fake green results.
  - Modifying existing test files will trigger a `force_ask` human approval gate (or `deny` in `strict` mode).
- **Mode B (Legitimate Requirement Change)**:
  - If a failing test genuinely contradicts a newly requested business requirement, **STOP**.
  - Explain the exact conflict between the existing test and the new spec, and ask the user to approve **Stage 1 (Spec/Test update)** before proceeding to **Stage 2 (Implementation)**.

## Workflow 1: Bug Ratchet (Mandatory for Every Bug Fix)

Never patch production code directly when a bug is reported:

1. **Reproduce First (Red)**: Author `1` minimal hermetic failing test reproducing the exact reported failure (requires human approval via `force_ask` or `spec` mode to add the new test). Confirm it fails before touching `src/`.
2. **Expand Adjacent Boundaries**: Add adjacent boundary tests (`N-1 / N / N+1`, empty/zero, malformed variants — target up to 10 high-value cases where meaningful) around the defect's root cause.
3. **Fix Production Code (Green)**: Modify `src/` only, running the **entire L1 hermetic suite** (not just one file) after every change until 100% green.
4. **Sibling Bug Sweep (举一反三)**: Search the codebase for the same root-cause pattern (e.g., identical unit conversion, unguarded slice index, missing timezone handling, same race condition). Repeat steps 1–3 for every sibling defect discovered until diminishing returns.

## Workflow 2: High-Frequency Refactoring & Context Hygiene

Clean code directly improves future AI next-token quality (*Garbage in, Garbage out*):

1. Ensure L0 + full L1 (+ relevant L2/L3) are **100% green** before refactoring.
2. Refactor in small, behavior-preserving increments (extract pure functions, shrink oversized files, delete dead code/redundant branches, clarify module boundaries).
3. Run the full L1 suite after each increment. Never mix behavioral changes and structural refactors in the same step.

## Mandatory Circuit Breaker (3–5 Attempts)

If the same failing test stays red after **3 to 5 consecutive edit-and-run attempts**:
1. **STOP** modifying code immediately (do not brute-force or burn tokens).
2. Report clearly to the user:
   - Exact failing test name and assertion diff
   - Top 2–3 root-cause hypotheses already tested and ruled out
   - Whether this indicates a spec ambiguity, missing seam, or upstream contract mismatch
3. Wait for human or Planner direction.

## Pre-Delivery Verification Checklist

Before declaring completion, run:
1. L0 strict compiler/linter check (zero warnings, zero new `any`/`.unwrap()`/`//nolint`).
2. Full L1 hermetic test suite (confirm zero regressions).
3. Anti-cheat check: `python3 <plugin>/scripts/check_anti_cheat.py --scan-only` (or with `--junit` and `--min-tests` if configured).
4. Relevant L2/L3 suites before PR submission.

## References

- Anti-reward-hacking & circuit-breaker rationale: [02-anti-hacking-and-flaky.md](../../references/02-anti-hacking-and-flaky.md)
- Mode A/B governance & blind spots: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
