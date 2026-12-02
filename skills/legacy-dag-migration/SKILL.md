---
name: legacy-dag-migration
description: >-
  Safely modernize, decouple, or port large legacy and hardware-coupled codebases
  (including cross-language rewrites across ANY source or target language):
  rank Top-50 hotspots, carve HAL/external seams, build a call/dependency graph
  with Tarjan SCC cycle condensation (via built-in 20+ language scanner, custom
  regexes, JSON edges, or Graphviz DOT) for parallel bottom-up migration, and cut
  over via Shadow Mode (Scientist / Diffy) or staged canary/OTA rollout.
---

# Legacy Modernization, AST-DAG Porting & Shadow Cutover

Replace high-risk "big-bang" rewrites with a deterministic, incrementally verified pipeline where **the legacy system itself acts as the test oracle**.

## Step 1: Rank Hotspots (Do Not Boil the Ocean)

80% of production defects cluster in 20% of frequently modified files. Rank target modules by:
`priority_score = bug_fixes_last_12m × commit_churn_last_12m`

Use `git log --since="1 year ago" --name-only` + defect tags to isolate the **Top 20–50 hotspot files** first. Leave untouched, stable 10-year-old files alone until they must change.

## Step 2: Wrap Outer Golden Master & Carve Hardware/External Seams

1. Before editing internals, apply `golden-master-and-e2e` to lock external black-box behavior with 1,000–10,000 real anonymized inputs + Canonical Scrubber + Explicit Deviation Ledger.
2. Insert ultra-thin **Seams** (Object Seam / Link Seam / HAL interface) at every boundary touching external APIs, databases, OS devices, or chip drivers.
3. Build high-fidelity **In-Memory Fakes** behind each seam (simulating disconnect, packet loss, disk errors, hardware events) so 95% of tests move off slow staging/device benches into 1-minute cloud memory runs. Keep real-device/staging checks at ~5% pre-release verification.

## Step 3: Build Call-Graph + Tarjan SCC Condensation (Strict DAG)

Real legacy code contains recursion and mutual call cycles—never assume a naive call graph is already a DAG.

Run [ast_dag_planner.py](../../scripts/ast_dag_planner.py) on the target directory (20+ built-in languages + user `custom_fn_def_patterns`), OR feed an external graph via `--edges graph.json` or `--dot graph.dot` (from `tree-sitter`, `Kythe`, `SCIP`, `LLVM`, `cflow`, `doxygen`, `mix xref`, `goda`, etc.):

```bash
python3 <plugin>/scripts/ast_dag_planner.py --root <target_dir> --format markdown
# Or for any niche/custom language via Graphviz DOT or JSON edge list:
python3 <plugin>/scripts/ast_dag_planner.py --dot callgraph.dot --format markdown
```

The planner will:
1. Extract function/module call dependencies across Go, Rust, TypeScript, Python, C, and C++.
2. Run **Tarjan's SCC algorithm** to collapse mutual recursion / circular dependency loops into atomic **SCC macro-nodes**.
3. Output strictly ordered **bottom-up migration waves** (Wave 0 = dependency-free leaves, Wave 1 = callers of Wave 0, ...).

### Critical Check: Catch Hidden Non-AST Dependencies
Static AST call graphs miss **implicit coupling**. Before starting Wave 0, audit and document:
- Shared global variables / singletons
- Implicit database tables, triggers, Redis keys, or message-queue topics
- Dynamic dispatch, reflection, callbacks, event buses, and C/C++ preprocessor macros

Combine static call graphs with dynamic traces (flamegraphs / runtime profiler / DB query logs) to capture hidden edges.

## Step 4: Parallel Bottom-Up Replacement & Mixed-Binary Equivalence

1. **Mine Runtime Specs**: Capture real input/output type distributions on legacy leaf functions via test runs before translating.
2. **Migrate Wave by Wave**: Independent nodes inside the same wave have zero mutual dependencies and can be migrated in parallel by isolated Worker Agents (each with fresh context).
3. **Co-Translate SCC Blocks**: Feed all functions inside an SCC cycle into a single context window (or break the cycle with an interface seam first).
4. **Verify Every Single Node**: Plug the translated function back via FFI / link seam / wrapper (`mixed-binary` or hybrid module) and verify **100% equivalence** against Golden Master + L1 tests before advancing to the next wave.

## Step 5: Shadow Mode Cutover (Code-Level & Traffic-Level)

Never hard-cut a rewritten production system without live differential proof:

1. **Code-Level Shadow (`Scientist` Pattern)**: Wrap legacy (`use`) and candidate (`try`) paths in-process; always return legacy output to users, swallow candidate exceptions safely, and log timing + normalized result diffs.
2. **Traffic-Level Shadow (`Diffy` 3-Replica Denoising / Envoy Mirroring)**: Mirror live read traffic to `Legacy-A`, `Legacy-B`, and `Candidate-C`. Fields that differ between `Legacy-A` and `Legacy-B` are automatically filtered as non-deterministic noise; investigate only candidate-unique diffs.
3. **Protect Stateful Writes (Side-Effect Sink)**: For write endpoints, **never execute irreversible external side effects twice** (billing, SMS, physical actuation). Intercept writes at the 5% shell into a **Side-Effect Sink** comparing intended SQL/RPC payloads, or use isolated shadow stores with periodic snapshot resyncs to prevent state divergence.
4. **Edge / Client Systems**: Require **modular, targeted (single-unit / canary group), rollback-safe OTA** so real-world A/B shadow comparison can run safely before full fleet rollout.
5. **Cutover Gate**: Every production diff feeds directly back into the **Bug Ratchet** (new permanent test case). Cut over only after sustained zero unexplained diffs across the agreed observation window (e.g., 5–30+ days for high-assurance systems).

## References

- Brownfield 6-step roadmap: [00-principles-and-metrics.md](../../references/00-principles-and-metrics.md)
- AST blind spots & Shadow write-safety patches: [03-redteam-patches-and-system-playbooks.md](../../references/03-redteam-patches-and-system-playbooks.md)
