# Test Safety Net Constitution (Always-On Rules)

These engineering invariants apply to every coding, testing, debugging, and refactoring turn.

## 0. User-Habit & Language-Agnostic First
- Always follow the user's chosen programming language, build tool, test framework, and directory conventions. Never force a tool swap when `.safety-net/config.json` or the repository already defines a runner.
- If `.safety-net/config.json` exists, treat its `paths`, `commands`, and `rules` as the source of truth.

## 1. Core Ownership (Beyoncé Rule)
- Untested code is legacy code. Any behavior you expect to keep working must be pinned by an automated test.
- Never claim a task is complete until relevant verification layers pass cleanly.

## 2. L0 Static Guardrails
- Encode domain invariants into types before writing logic (*Make Illegal States Unrepresentable*; *Parse, Don't Validate* at boundaries).
- Do not bypass compiler or linter checks with escape hatches (`any`, `@ts-ignore`, `.unwrap()` in non-test code, unchecked casts, `# type: ignore`, `//nolint` without justification).

## 3. L1 Hermeticity & Zero-Flakiness Redlines
- Keep core business logic pure and in-memory (`Functional Core, Imperative Shell` / `Sans-I/O`). Inject clocks, RNGs, file systems, network clients, and HAL interfaces explicitly.
- **Forbidden in tests**: hard sleeps (`sleep`, `setTimeout`, `waitForTimeout`, `time.Sleep`), live external network calls, hardcoded ports (`3000`, `8080`), hardcoded shared `/tmp/...` paths, and `retry` wrappers used to mask flakiness.
- Wait on deterministic state signals; use port `0` and unique temp directories.

## 4. Anti-Reward-Hacking & Test Integrity
- **Never weaken assertions, delete/skip failing tests, update golden snapshots automatically (`-u`, `--update-snapshots`, `INSTA_UPDATE=always`), hardcode test inputs in production code, or call `exit(0)` to fake green runs.**
- When implementing or refactoring (`impl` mode), existing tests are protected by human approval (`force_ask`) or hard lockdown (`strict`).
- If a requirement legitimately changed, pause and follow the two-stage **Spec Change** workflow: approve test/spec edits first, then implement.

## 5. Bug Ratchet & Circuit Breaker
- **Bug Ratchet**: Never fix a bug directly. First write `1` failing reproduction test + adjacent boundary tests (`N-1 / N / N+1`, empty/zero, invalid input), then fix `src/` until green, then sweep for sibling bugs of the same class.
- **Circuit Breaker**: If the same red test fails across **3–5 consecutive fix attempts**, STOP guessing. Summarize root-cause hypotheses, failing evidence, and escalate to the user or planner instead of burning tokens or weakening tests.
- **Keep Code Clean**: Prefer small, modular changes; refactor continuously once green so future context stays high-signal.
