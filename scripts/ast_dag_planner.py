#!/usr/bin/env python3
"""Universal Call-Graph / Dependency Graph + Tarjan SCC + Bottom-Up Wave Planner.

Supports ANY language via three layers:
  1. External graph import (`--edges graph.json` or `--dot graph.dot`) from any
     compiler/indexer (`tree-sitter`, `Kythe`, `SCIP`, `LLVM`, `cflow`, `mix xref`,
     `goda`, `cargo-modules`, etc.) — 100% language-agnostic.
  2. Built-in symbol-graph scanning for 20+ mainstream & niche languages:
     Python (exact AST), Go, Rust, TS/JS, C, C++, Zig, Elixir, Gleam, Swift,
     Kotlin, Java, C#, Ruby, PHP, Lua, Nim, Julia, Solidity, Move, OCaml, Haskell.
  3. User-supplied regex patterns in `.safety-net/config.json` (`rules.custom_fn_def_patterns`)
     for proprietary or rare DSLs.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from safety_net_config import load_config

SKIP_DIRS = {
    ".git", "node_modules", "target", "build", "dist", "vendor", ".venv",
    "__pycache__", "_build", "deps", ".zig-cache", "zig-out",
}

LANG_DEF_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    # Tier-1 6 languages
    ".go": (re.compile(r"^\s*func\s+(?:\([^)]+\)\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".rs": (re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)"),),
    ".ts": (
        re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*[<(]"),
        re.compile(r"^\s*(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\("),
    ),
    ".tsx": (
        re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*[<(]"),
        re.compile(r"^\s*(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\("),
    ),
    ".js": (
        re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),
        re.compile(r"^\s*(?:export\s+)?const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\("),
    ),
    ".c": (re.compile(r"^[A-Za-z_][A-Za-z0-9_\s\*]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{"),),
    ".cc": (re.compile(r"^[A-Za-z_][A-Za-z0-9_:\s\*&<>]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*(?:const\s*)?\{"),),
    ".cpp": (re.compile(r"^[A-Za-z_][A-Za-z0-9_:\s\*&<>]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*(?:const\s*)?\{"),),
    # Extended mainstream & niche languages
    ".zig": (re.compile(r"^\s*(?:pub\s+)?(?:export\s+|inline\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".gleam": (re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".ex": (re.compile(r"^\s*defp?\s+([A-Za-z_][A-Za-z0-9_?!]*)\s*\("),),
    ".exs": (re.compile(r"^\s*defp?\s+([A-Za-z_][A-Za-z0-9_?!]*)\s*\("),),
    ".swift": (re.compile(r"^\s*(?:public\s+|private\s+|internal\s+|fileprivate\s+)?(?:static\s+)?func\s+([A-Za-z_][A-Za-z0-9_]*)"),),
    ".kt": (re.compile(r"^\s*(?:public\s+|private\s+|internal\s+)?(?:suspend\s+)?fun\s+(?:<[^>]+>\s*)?([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".java": (re.compile(r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:final\s+)?[A-Za-z0-9_<>\[\]]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{"),),
    ".cs": (re.compile(r"^\s*(?:public|private|protected|internal)?\s*(?:static\s+|async\s+|virtual\s+|override\s+)*[A-Za-z0-9_<>\[\]?]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{"),),
    ".rb": (re.compile(r"^\s*def\s+(?:self\.)?([A-Za-z_][A-Za-z0-9_?!]*)"),),
    ".php": (re.compile(r"^\s*(?:public|private|protected)?\s*(?:static\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".lua": (re.compile(r"^\s*(?:local\s+)?function\s+(?:[A-Za-z0-9_]+[.:])?([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".nim": (re.compile(r"^\s*(?:proc|func)\s+([A-Za-z_][A-Za-z0-9_]*)\*?\s*\("),),
    ".jl": (re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_!]*)\s*\("),),
    ".sol": (re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),),
    ".move": (re.compile(r"^\s*(?:public(?:\([^)]*\))?\s+)?(?:entry\s+)?fun\s+([A-Za-z_][A-Za-z0-9_]*)\s*[<(]"),),
    ".ml": (re.compile(r"^\s*let\s+(?:rec\s+)?([a-z_][A-Za-z0-9_']*)\s+[a-z_(]"),),
    ".hs": (re.compile(r"^([a-z_][A-Za-z0-9_']*)\s+[a-zA-Z0-9_()\[\]\s]*="),),
}

CALL_TOKEN_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
WORD_TOKEN_RE = re.compile(r"\b([a-zA-Z_][A-Za-z0-9_']*)\b")
DOT_EDGE_RE = re.compile(r"""^\s*"?([^"\s>;-]+)"?\s*->\s*"?([^"\s;\[]+)"?""")

KEYWORDS = {
    "if", "for", "while", "switch", "match", "catch", "return", "else", "def", "fn",
    "func", "function", "let", "const", "var", "pub", "public", "private", "do", "end",
}


@dataclass(frozen=True)
class SCCUnit:
    unit_id: str
    nodes: tuple[str, ...]
    is_cycle: bool
    deps: tuple[str, ...]


def tarjan_scc(graph: dict[str, set[str]]) -> list[tuple[str, ...]]:
    all_nodes: set[str] = set(graph.keys())
    for targets in graph.values():
        all_nodes.update(targets)

    index = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    sccs: list[tuple[str, ...]] = []

    def strongconnect(v: str) -> None:
        nonlocal index
        indices[v] = index
        lowlink[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)

        for w in sorted(graph.get(v, set())):
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])

        if lowlink[v] == indices[v]:
            comp: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(tuple(sorted(comp)))

    for node in sorted(all_nodes):
        if node not in indices:
            strongconnect(node)
    return sccs


def build_bottom_up_waves(graph: dict[str, set[str]]) -> dict[str, Any]:
    sccs = tarjan_scc(graph)
    node_to_unit: dict[str, str] = {}
    units_raw: dict[str, tuple[str, ...]] = {}

    for idx, comp in enumerate(sorted(sccs, key=lambda c: c[0])):
        uid = f"U{idx}"
        units_raw[uid] = comp
        for n in comp:
            node_to_unit[n] = uid

    unit_deps: dict[str, set[str]] = {uid: set() for uid in units_raw}
    for u, targets in graph.items():
        u_uid = node_to_unit[u]
        for v in targets:
            v_uid = node_to_unit[v]
            if v_uid != u_uid:
                unit_deps[u_uid].add(v_uid)

    units: dict[str, SCCUnit] = {}
    for uid, comp in units_raw.items():
        has_self_loop = len(comp) == 1 and comp[0] in graph.get(comp[0], set())
        units[uid] = SCCUnit(
            unit_id=uid,
            nodes=comp,
            is_cycle=(len(comp) > 1 or has_self_loop),
            deps=tuple(sorted(unit_deps[uid])),
        )

    wave_of: dict[str, int] = {}

    def compute_wave(uid: str) -> int:
        if uid in wave_of:
            return wave_of[uid]
        deps = units[uid].deps
        w = 0 if not deps else 1 + max(compute_wave(d) for d in deps)
        wave_of[uid] = w
        return w

    for uid in units:
        compute_wave(uid)

    waves_map: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for uid in sorted(units.keys(), key=lambda k: (wave_of[k], units[k].nodes[0])):
        u = units[uid]
        waves_map[wave_of[uid]].append(
            {
                "unit_id": u.unit_id,
                "nodes": list(u.nodes),
                "is_cycle": u.is_cycle,
                "depends_on_units": list(u.deps),
            }
        )

    waves = [{"wave": w, "units": waves_map[w]} for w in sorted(waves_map.keys())]
    cycles = [{"unit_id": u.unit_id, "nodes": list(u.nodes)} for u in units.values() if u.is_cycle]
    return {
        "total_nodes": len(node_to_unit),
        "total_units": len(units),
        "cycle_count": len(cycles),
        "cycles": cycles,
        "waves": waves,
    }


def parse_dot_graph(dot_text: str) -> dict[str, set[str]]:
    """Parse Graphviz DOT edge statements (`"a" -> "b";`) exported by any external tool."""
    graph: dict[str, set[str]] = defaultdict(set)
    for line in dot_text.splitlines():
        m = DOT_EDGE_RE.match(line)
        if m:
            u, v = m.group(1), m.group(2)
            graph[u].add(v)
            graph.setdefault(v, set())
    return dict(graph)


def extract_python_call_graph(root: Path) -> dict[str, set[str]]:
    defs: dict[str, str] = {}
    parsed: list[tuple[str, ast.AST]] = []
    for path in sorted(root.rglob("*.py")):
        if any(p in SKIP_DIRS for p in path.parts):
            continue
        rel = path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"), filename=rel)
        except SyntaxError:
            continue
        parsed.append((rel, tree))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fq = f"{rel}::{node.name}"
                defs[node.name] = fq

    graph: dict[str, set[str]] = {fq: set() for fq in defs.values()}
    for rel, tree in parsed:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                caller = f"{rel}::{node.name}"
                graph.setdefault(caller, set())
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        callee_name = None
                        if isinstance(sub.func, ast.Name):
                            callee_name = sub.func.id
                        elif isinstance(sub.func, ast.Attribute):
                            callee_name = sub.func.attr
                        if callee_name and callee_name in defs:
                            graph[caller].add(defs[callee_name])
    return graph


def extract_heuristic_call_graph(
    root: Path,
    custom_def_patterns: list[str] | None = None,
) -> dict[str, set[str]]:
    custom_rxs = tuple(re.compile(p) for p in (custom_def_patterns or []))
    file_funcs: list[tuple[str, str, str, list[tuple[str, int]]]] = []
    symbol_index: dict[str, str] = {}

    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(p in SKIP_DIRS for p in path.parts):
            continue
        ext = path.suffix.lower()
        patterns = LANG_DEF_PATTERNS.get(ext, ()) + custom_rxs
        if not patterns:
            continue
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        defs_in_file: list[tuple[str, int]] = []
        for idx, line in enumerate(lines):
            for rx in patterns:
                m = rx.match(line)
                if m:
                    name = m.group(1)
                    if name not in KEYWORDS:
                        fq = f"{rel}::{name}"
                        defs_in_file.append((fq, idx))
                        symbol_index.setdefault(name, fq)
                    break
        if defs_in_file:
            file_funcs.append((rel, ext, text, defs_in_file))

    graph: dict[str, set[str]] = {fq: set() for _, _, _, defs in file_funcs for fq, _ in defs}
    for _, ext, text, defs in file_funcs:
        lines = text.splitlines()
        token_re = WORD_TOKEN_RE if ext in {".hs", ".ml", ".rb"} else CALL_TOKEN_RE
        for i, (caller_fq, start_line) in enumerate(defs):
            end_line = defs[i + 1][1] if i + 1 < len(defs) else len(lines)
            first_line = lines[start_line]
            header_tail = ""
            for delim in ("{", "=>", "=", "do"):
                pos = first_line.find(delim)
                if pos != -1:
                    header_tail = first_line[pos + len(delim) :]
                    break
            body = "\n".join([header_tail, *lines[start_line + 1 : end_line]])
            for m in token_re.finditer(body):
                callee = symbol_index.get(m.group(1))
                if callee:
                    graph[caller_fq].add(callee)
    return graph


def extract_combined_graph(root: Path, config: dict[str, Any] | None = None) -> dict[str, set[str]]:
    custom_defs = config.get("rules", {}).get("custom_fn_def_patterns", []) if config else []
    py_g = extract_python_call_graph(root)
    other_g = extract_heuristic_call_graph(root, custom_def_patterns=custom_defs)
    merged: dict[str, set[str]] = defaultdict(set)
    for g in (py_g, other_g):
        for k, vals in g.items():
            merged[k].update(vals)
    return dict(merged)


def format_markdown(plan: dict[str, Any]) -> str:
    lines = [
        "# AST-DAG Bottom-Up Migration Plan",
        "",
        f"- **Total symbols**: {plan['total_nodes']}",
        f"- **Condensed DAG units**: {plan['total_units']}",
        f"- **Detected SCC cycles**: {plan['cycle_count']}",
        "",
    ]
    if plan["cycles"]:
        lines.append("## Detected Cycles (SCC Atomic Units)")
        for c in plan["cycles"]:
            lines.append(f"- `{c['unit_id']}`: {', '.join(f'`{n}`' for n in c['nodes'])}")
        lines.append("")

    lines.append("## Bottom-Up Migration Waves (Parallel Within Each Wave)")
    for wave in plan["waves"]:
        lines.append(f"### Wave {wave['wave']} ({len(wave['units'])} unit(s))")
        for u in wave["units"]:
            tag = " **[SCC CYCLE — co-migrate or break seam]**" if u["is_cycle"] else ""
            deps = ", ".join(u["depends_on_units"]) if u["depends_on_units"] else "none (leaf)"
            nodes_str = ", ".join(f"`{n}`" for n in u["nodes"])
            lines.append(f"- `{u['unit_id']}`{tag}: {nodes_str} (depends on: {deps})")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Universal Call-Graph + Tarjan SCC Bottom-Up Migration Planner")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--root", help="Source directory to scan (20+ languages + custom regexes)")
    src.add_argument("--edges", help="JSON file mapping caller -> [callees] from any external indexer")
    src.add_argument("--dot", help="Graphviz DOT file (`a -> b;`) from cflow/doxygen/goda/mix/etc.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    if args.edges:
        raw = json.loads(Path(args.edges).read_text(encoding="utf-8"))
        graph = {str(k): {str(v) for v in vals} for k, vals in raw.items()}
    elif args.dot:
        graph = parse_dot_graph(Path(args.dot).read_text(encoding="utf-8"))
    else:
        root = Path(args.root).resolve()
        graph = extract_combined_graph(root, config=load_config(root))

    plan = build_bottom_up_waves(graph)
    if args.format == "json":
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        print(format_markdown(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
