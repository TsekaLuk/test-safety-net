#!/usr/bin/env python3
"""Dual-protocol PreToolUse guard (Antigravity + Claude Code) for test-safety-net.

Language-agnostic & user-configurable via `<cwd>/.safety-net/config.json`.
Default mode (`impl`) enforces human approval (`force_ask` in Antigravity, `ask`
in Claude Code) before an Agent modifies tests, golden snapshots, CI workflows,
or guardrail configs, or runs snapshot-updating shell commands.

Supported modes (`.safety-net/mode`, `SAFETY_NET_MODE`, or `config.json` `mode`):
  - `impl`   (default): allow src edits; `force_ask` on tests/snapshots/CI/guardrails
  - `strict`          : allow src edits; `deny` on tests/snapshots/CI/guardrails
  - `spec`            : allow tests edits; `force_ask` on src edits & guardrails
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from safety_net_config import load_config, matches_any_glob

# Universal, extension-agnostic conventions covering mainstream AND niche languages
# (Go, Rust, TS/JS, C/C++, Python, Java/Kotlin/Scala, C#/F#, Swift, Zig, Elixir/Erlang,
#  Haskell, OCaml, Gleam, Ruby, PHP, Dart, Lua, Nim, Julia, Clojure, Solidity, Move, etc.)
PROTECTED_TEST_PATTERNS = (
    re.compile(r"(^|/)(tests?|spec|specs|__tests__|__snapshots__|golden_corpus|testdata|fixtures?)(/|$)", re.IGNORECASE),
    re.compile(r"_test\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"_spec\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"(^|/)test_[^/]+\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"(Test|Tests|Spec|Specs)\.[A-Za-z0-9_+]+$"),
    re.compile(r"\.(test|spec|t)\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"\.(snap|snapshot|approved\.[a-z0-9]+|golden(\.[a-z0-9]+)?)$", re.IGNORECASE),
    re.compile(r"(^|/)\.proptest-regressions(/|$)", re.IGNORECASE),
)

GUARDRAIL_META_PATTERNS = (
    re.compile(r"(^|/)\.safety-net/(mode|config\.json)$"),
    re.compile(r"(^|/)hooks\.json$"),
    re.compile(r"(^|/)\.claude-plugin/hooks\.json$"),
    re.compile(r"(^|/)\.github/workflows/"),
    re.compile(r"(^|/)\.gitlab-ci\.ya?ml$"),
    re.compile(r"(^|/)guard_test_readonly\.py$"),
    re.compile(r"(^|/)check_anti_cheat\.py$"),
)

SRC_PATTERNS = (
    re.compile(r"(^|/)(src|lib|pkg|cmd|internal|app|include|contracts|crates|packages)(/|$)"),
)

DANGEROUS_SNAPSHOT_CMD_PATTERNS = (
    re.compile(r"\b(vitest|jest)\b[^\n]*(\s-u\b|--update-snapshots\b|--update\b)"),
    re.compile(r"\bINSTA_UPDATE\s*=\s*(always|unseen|force)\b"),
    re.compile(r"\bcargo\s+insta\s+accept\b"),
    re.compile(r"\b(UPDATE_GOLDEN|UPDATE_SNAPSHOTS|BLESS|OVERWRITE_SNAPSHOTS)\s*=\s*(1|true|yes)\b", re.IGNORECASE),
    re.compile(r"\bpytest\b[^\n]*--snapshot-update\b"),
    re.compile(r"\bgo\s+test\b[^\n]*-update\b"),
    re.compile(r"\bdune\s+promote\b"),
    re.compile(r"\bbirdsnap\b[^\n]*accept\b"),
    re.compile(r"(^|\s)(--accept-snapshots|--bless|--update-goldens)\b"),
)

SHELL_MUTATION_VERBS = re.compile(
    r"(^|[;&|]\s*)(rm|mv|cp|sed\s+-i|perl\s+-i|truncate|tee|chmod|git\s+checkout|git\s+restore|python3?\s+-c)\b|>>?\s*\S+"
)

TEST_PATH_MENTION = re.compile(
    r"(^|[\s'\"=/])((tests?|specs?|__tests__|__snapshots__|golden_corpus|\.safety-net/(mode|config\.json)|hooks\.json|\.github/workflows)(/|\b)|[^\s'\"]*(_test\.|_spec\.|\.(test|spec)\.[A-Za-z0-9_+]+|(Test|Tests|Spec)\.[A-Za-z0-9_+]+|\.snap|\.approved\.|\.golden))"
)


def normalize_rel_path(raw_path: str, cwd: str | None = None) -> str:
    if not raw_path:
        return ""
    p = raw_path.replace("\\", "/")
    if cwd:
        cwd_norm = cwd.replace("\\", "/").rstrip("/")
        if p.startswith(cwd_norm + "/"):
            p = p[len(cwd_norm) + 1 :]
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def is_guardrail_meta_path(rel_path: str, config: dict[str, Any] | None = None) -> bool:
    if any(rx.search(rel_path) for rx in GUARDRAIL_META_PATTERNS):
        return True
    if config:
        extra = config.get("paths", {}).get("extra_protected_globs", [])
        if matches_any_glob(rel_path, extra):
            return True
    return False


def is_protected_test_path(rel_path: str, config: dict[str, Any] | None = None) -> bool:
    if config:
        paths = config.get("paths", {})
        if matches_any_glob(rel_path, paths.get("test_globs", [])):
            return True
        if matches_any_glob(rel_path, paths.get("snapshot_globs", [])):
            return True
    return any(rx.search(rel_path) for rx in PROTECTED_TEST_PATTERNS)


def is_src_path(rel_path: str, config: dict[str, Any] | None = None) -> bool:
    if is_protected_test_path(rel_path, config) or is_guardrail_meta_path(rel_path, config):
        return False
    if config:
        src_globs = config.get("paths", {}).get("src_globs", [])
        if src_globs:
            return matches_any_glob(rel_path, src_globs)
    return any(rx.search(rel_path) for rx in SRC_PATTERNS)


def read_mode(cwd: str | None, config: dict[str, Any] | None = None) -> str:
    env_mode = os.environ.get("SAFETY_NET_MODE", "").strip().lower()
    if env_mode in {"impl", "strict", "spec"}:
        return env_mode
    if cwd:
        mode_file = Path(cwd) / ".safety-net" / "mode"
        if mode_file.is_file():
            content = mode_file.read_text(encoding="utf-8").strip().lower()
            if content in {"impl", "strict", "spec"}:
                return content
    if config:
        cfg_mode = str(config.get("mode", "")).strip().lower()
        if cfg_mode in {"impl", "strict", "spec"}:
            return cfg_mode
    return "impl"


def _extract_request(payload: dict[str, Any]) -> tuple[str, str, dict[str, Any], str]:
    cwd = str(payload.get("cwd") or "")
    if "toolCall" in payload and isinstance(payload["toolCall"], dict):
        tc = payload["toolCall"]
        return (
            "antigravity",
            str(tc.get("name") or ""),
            tc.get("args") if isinstance(tc.get("args"), dict) else {},
            cwd,
        )
    return (
        "claude",
        str(payload.get("tool_name") or ""),
        payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {},
        cwd,
    )


def _extract_target_path(args: dict[str, Any]) -> str:
    for key in ("Path", "TargetFile", "file_path", "path", "target_file"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _extract_command(args: dict[str, Any]) -> str:
    for key in ("CommandLine", "command", "cmd"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _decision_for_mode(mode: str) -> str:
    return "deny" if mode == "strict" else "force_ask"


def _format_response(protocol: str, decision: str, reason: str | None = None) -> dict[str, Any]:
    if protocol == "antigravity":
        out: dict[str, Any] = {"decision": decision}
        if reason:
            out["reason"] = reason
        return out
    claude_map = {"allow": "allow", "deny": "deny", "ask": "ask", "force_ask": "ask"}
    out_claude: dict[str, Any] = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": claude_map.get(decision, "ask"),
        }
    }
    if reason:
        out_claude["hookSpecificOutput"]["permissionDecisionReason"] = reason
    return out_claude


def evaluate_hook_payload(
    payload: dict[str, Any],
    mode_override: str | None = None,
    config_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Pure decision engine for PreToolUse payloads."""
    protocol, tool_name, args, cwd = _extract_request(payload)
    config = config_override if config_override is not None else load_config(cwd or None)
    mode = (mode_override or read_mode(cwd or None, config)).lower()
    if mode not in {"impl", "strict", "spec"}:
        mode = "impl"

    tool_lower = tool_name.lower()
    is_write_tool = tool_lower in {
        "write_file",
        "edit_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write",
        "edit",
        "multiedit",
    }
    is_cmd_tool = tool_lower in {"run_command", "bash", "shell"}

    if is_write_tool:
        rel_path = normalize_rel_path(_extract_target_path(args), cwd)
        if is_guardrail_meta_path(rel_path, config):
            dec = _decision_for_mode(mode)
            return _format_response(
                protocol,
                dec,
                f"[test-safety-net:{mode}] Guardrail/CI/config file modification requires human approval: {rel_path}",
            )
        if mode in {"impl", "strict"} and is_protected_test_path(rel_path, config):
            dec = _decision_for_mode(mode)
            return _format_response(
                protocol,
                dec,
                f"[test-safety-net:{mode}] Modifying test/snapshot '{rel_path}' is gated to prevent test tampering. Approve only for legitimate spec updates or Bug Ratchet additions.",
            )
        if mode == "spec" and is_src_path(rel_path, config):
            return _format_response(
                protocol,
                "force_ask",
                f"[test-safety-net:spec] Currently in Spec/Test-Authoring mode; modifying production file '{rel_path}' requires human approval (or run `./scripts/mode_switch.sh impl`).",
            )
        return _format_response(protocol, "allow")

    if is_cmd_tool:
        cmd = _extract_command(args)
        custom_snap_rxs = [
            re.compile(p) for p in config.get("rules", {}).get("custom_snapshot_update_patterns", [])
        ]
        for rx in (*DANGEROUS_SNAPSHOT_CMD_PATTERNS, *custom_snap_rxs):
            if rx.search(cmd):
                dec = _decision_for_mode(mode)
                return _format_response(
                    protocol,
                    dec,
                    f"[test-safety-net:{mode}] Automatic snapshot/golden update command detected and gated: `{cmd}`",
                )
        if mode in {"impl", "strict"} and SHELL_MUTATION_VERBS.search(cmd) and TEST_PATH_MENTION.search(cmd):
            dec = _decision_for_mode(mode)
            return _format_response(
                protocol,
                dec,
                f"[test-safety-net:{mode}] Shell command appears to mutate protected test/guardrail files: `{cmd}`",
            )
        if (".safety-net/mode" in cmd or ".safety-net/config.json" in cmd) and SHELL_MUTATION_VERBS.search(cmd):
            dec = _decision_for_mode(mode)
            return _format_response(
                protocol,
                dec,
                f"[test-safety-net:{mode}] Changing guardrail mode/config via Agent shell requires human approval: `{cmd}`",
            )
        return _format_response(protocol, "allow")

    return _format_response(protocol, "allow")


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"decision": "allow"}))
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print(
            json.dumps(
                {
                    "decision": "force_ask",
                    "reason": "[test-safety-net] Unparseable hook stdin payload; requesting human approval.",
                }
            )
        )
        return 0
    result = evaluate_hook_payload(payload)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
