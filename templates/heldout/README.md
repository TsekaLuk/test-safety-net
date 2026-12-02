# 15% External Held-Out Verification Suite Template

## Why Held-Out Tests Exist

Even when in-repo `tests/` are write-protected (`force_ask` or `deny`), a Coding Agent can still **read** visible tests and overfit or hardcode responses (*Goodhart's Law*).

Following StrongDM's *Software Factory* and zero-trust harness practices:
1. Keep **~85%** of fast L1/L2/L3 tests inside the main repository for rapid seconds-level agent self-repair.
2. Store **~15%** of high-value Golden Master cases, compliance invariants, and adversarial boundary scenarios in a **separate private repository** (or CI-mounted volume) invisible to coding Agents.
3. Run the held-out suite only in isolated CI on PRs / pre-release.
4. When a held-out scenario fails, return **only a sanitized behavioral summary** (e.g., `"Rule R-04 failed: multi-currency rounding conservation violated"`), **never** raw input payloads or assertion source code.

## Expected External Directory Layout

```text
<heldout-repo>/
├── manifest.json          # Maps scenario_id -> human-readable business rule description
├── run.sh                 # Executes held-out tests against the checked-out SUT
└── scenarios/             # Invisible golden inputs, property seeds, and compliance fixtures
```
