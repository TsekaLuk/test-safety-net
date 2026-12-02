#!/usr/bin/env python3
"""Shared declarative config loader (`.safety-net/config.json`) for test-safety-net.

User configuration ALWAYS wins over built-in defaults so any language (mainstream,
niche, or proprietary DSL) and any build/test runner (`just`, `bazel`, `nix`,
`zig`, `mix`, `gleam`, `dune`, `forge`, `swift`, etc.) works seamlessly.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "language": "auto",
    "mode": "impl",
    "paths": {
        "test_globs": [],
        "src_globs": [],
        "snapshot_globs": [],
        "extra_protected_globs": [],
        "exclude_globs": [],
    },
    "commands": {
        "l0_check": "",
        "l1_test": "",
        "l1_flake_cmd": "",
        "l2_contract": "",
        "l3_e2e": "",
        "l4_pbt": "",
        "l4_dst": "",
        "mutation_cmd": "",
        "callgraph_export": "",
    },
    "rules": {
        "min_mutation_score": 80,
        "flake_count": 100,
        "quarantine_sla_hours": 72,
        "custom_snapshot_update_patterns": [],
        "custom_sleep_patterns": [],
        "custom_exit_zero_patterns": [],
        "custom_fn_def_patterns": [],
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for k, v in base.items():
        if isinstance(v, dict):
            merged[k] = _deep_merge(v, override.get(k, {}) if isinstance(override.get(k), dict) else {})
        elif k in override:
            merged[k] = override[k]
        else:
            merged[k] = list(v) if isinstance(v, list) else v
    for k, v in override.items():
        if k not in merged:
            merged[k] = v
    return merged


def load_config(cwd: str | Path | None = None) -> dict[str, Any]:
    """Load `<cwd>/.safety-net/config.json` (or `SAFETY_NET_CONFIG`) merged over defaults."""
    cfg_path: Path | None = None
    env_cfg = os.environ.get("SAFETY_NET_CONFIG", "").strip()
    if env_cfg:
        cfg_path = Path(env_cfg)
    elif cwd:
        cfg_path = Path(cwd) / ".safety-net" / "config.json"

    if cfg_path and cfg_path.is_file():
        try:
            user_data = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(user_data, dict):
                return _deep_merge(DEFAULT_CONFIG, user_data)
        except (OSError, json.JSONDecodeError):
            pass
    return _deep_merge(DEFAULT_CONFIG, {})


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Convert a standard POSIX glob (supporting `**/` zero-or-more dirs) to a regex."""
    norm = pattern.replace("\\", "/").lstrip("./")
    parts: list[str] = ["^"]
    i = 0
    n = len(norm)
    while i < n:
        if norm[i : i + 3] == "**/":
            parts.append("(?:.*/)?")
            i += 3
        elif norm[i : i + 2] == "**":
            parts.append(".*")
            i += 2
        elif norm[i] == "*":
            parts.append("[^/]*")
            i += 1
        elif norm[i] == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(norm[i]))
            i += 1
    parts.append("$")
    return re.compile("".join(parts))


def matches_any_glob(rel_path: str, globs: list[str]) -> bool:
    if not rel_path or not globs:
        return False
    norm = rel_path.replace("\\", "/").lstrip("./")
    return any(glob_to_regex(pat).match(norm) for pat in globs)
