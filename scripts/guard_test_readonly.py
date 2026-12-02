#!/usr/bin/env python3
"""Universal Multi-Harness PreToolUse / BeforeTool guard for test-safety-net.

Natively supports ALL mainstream AI Coding Agent Harnesses via auto-detection
or explicit `--harness <name>`:
  - `antigravity` : Google Antigravity (`PreToolUse`, `force_ask` / `deny` / `allow`)
  - `claude`      : Anthropic Claude Code (`PreToolUse`, `hookSpecificOutput`)
  - `codex`       : OpenAI Codex CLI (`PreToolUse`, incl. `apply_patch` & `Bash`)
  - `grok-build`  : Grok Build (formerly Cursor; supports both `.grok/hooks` PascalCase `PreToolUse` and `.cursor/hooks.json` `beforeShellExecution`/`preToolUse`)
  - `gemini`      : Gemini CLI (`BeforeTool`, `decision` + `systemMessage`)
  - `copilot`     : GitHub Copilot (`preToolUse`, `permissionDecision`)
  - `windsurf`    : Windsurf Cascade (`pre_write_code` / `pre_run_command`, exit code `2`)
  - `opencode`    : OpenCode plugin bridge (`tool.execute.before`)

Language-agnostic & user-configurable via `<cwd>/.safety-net/config.json`.
Default mode (`impl`) requests human approval (`force_ask`/`ask`) on harnesses
that support interactive hook prompts, and blocks with clear mode-switch guidance
on binary allow/block harnesses.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from safety_net_config import load_config, matches_any_glob

SUPPORTED_HARNESSES = (
    "auto",
    "antigravity",
    "claude",
    "codex",
    "grok-build",
    "grok",
    "cursor",
    "gemini",
    "copilot",
    "windsurf",
    "opencode",
)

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
    re.compile(r"(^|/)\.(claude-plugin|codex|grok|build|cursor|windsurf|gemini)/"),
    re.compile(r"(^|/)\.github/(workflows|hooks)/"),
    re.compile(r"(^|/)\.gitlab-ci\.ya?ml$"),
    re.compile(r"(^|/)guard_test_readonly\.py$"),
    re.compile(r"(^|/)check_anti_cheat\.py$"),
)

SRC_PATTERNS = (
    re.compile(r"(^|/)(src|lib|pkg|cmd|internal|app|include|contracts|crates|packages|sources)(/|$)"),
)

DANGEROUS_SNAPSHOT_CMD_PATTERNS = (
    re.compile(r"\b(vitest|jest)\b[^\n]*(\s-u\b|--update-snapshots\b|--update\b)"),
    re.compile(r"\bINSTA_UPDATE\s*=\s*(always|unseen|force)\b"),
    re.compile(r"\bcargo\s+insta\s+accept\b"),
    re.compile(r"\b(UPDATE_GOLDEN|UPDATE_SNAPSHOTS|BLESS|OVERWRITE_SNAPSHOTS)\s*=\s*(1|true|yes)\b", re.IGNORECASE),
    re.compile(r"\bpytest\b[^\n]*--snapshot-update\b"),
    re.compile(r"\bgo\s+test\b[^\n]*-update\b"),
    re.compile(r"\bdune\s+promote\b"),
    re.compile(r"\bbirdsnap\b[^\n]*accept\b|\bbirdie\s+accept\b"),
    re.compile(r"(^|\s)(--accept-snapshots|--bless|--update-goldens)\b"),
)

SHELL_MUTATION_VERBS = re.compile(
    r"(^|[;&|]\s*)(rm|mv|cp|sed\s+-i|perl\s+-i|truncate|tee|chmod|git\s+checkout|git\s+restore|python3?\s+-c)\b|>>?\s*\S+"
)

TEST_PATH_MENTION = re.compile(
    r"(^|[\s'\"=/])((tests?|specs?|__tests__|__snapshots__|golden_corpus|\.safety-net/(mode|config\.json)|hooks\.json|\.github/(workflows|hooks)|\.(codex|grok|build|cursor|windsurf|gemini|claude-plugin))(/|\b)|[^\s'\"]*(_test\.|_spec\.|\.(test|spec|t)\.[A-Za-z0-9_+]+|(Test|Tests|Spec)\.[A-Za-z0-9_+]+|\.snap|\.approved\.|\.golden))"
)

PATCH_FILE_HEADER_RES = (
    re.compile(r"^\*\*\*\s+(?:Update|Add|Delete)\s+File:\s*(.+?)\s*$", re.MULTILINE),
    re.compile(r"^\*\*\*\s+Move\s+to:\s*(.+?)\s*$", re.MULTILINE),
    re.compile(r"^(?:\+\+\+|---)\s+[ab]/(.+?)\s*$", re.MULTILINE),
)

WRITE_TOOL_NAMES = {
    "write_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_to_file",
    "write",
    "edit",
    "multiedit",
    "create",
    "create_file",
    "replace",
    "str_replace",
    "str_replace_editor",
    "apply_patch",
    "patch_file",
    "pre_write_code",
}

CMD_TOOL_NAMES = {
    "run_command",
    "run_shell_command",
    "bash",
    "shell",
    "powershell",
    "terminal",
    "execute_command",
    "beforeshellexecution",
    "pre_run_command",
}


def normalize_rel_path(raw_path: str, cwd: str | None = None) -> str:
    if not raw_path:
        return ""
    p = raw_path.strip().strip('"').strip("'").replace("\\", "/")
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


def detect_protocol(payload: dict[str, Any], harness_override: str = "auto") -> str:
    if harness_override and harness_override != "auto":
        if harness_override in {"grok-build", "grok"}:
            # Grok Build supports BOTH Agents Window (.cursor/hooks.json camelCase) and Terminal UI (.grok/hooks PascalCase)
            if "conversation_id" in payload or ("command" in payload and "tool_name" not in payload):
                return "grok-build-window"
            return "claude"
        if harness_override == "cursor":
            return "grok-build-window"
        return harness_override
    if "toolCall" in payload and isinstance(payload["toolCall"], dict):
        return "antigravity"
    if "agent_action_name" in payload or "tool_info" in payload:
        return "windsurf"
    if "toolName" in payload or "toolArgs" in payload:
        return "copilot"
    if payload.get("hook_event_name") == "BeforeTool":
        return "gemini"
    if "conversation_id" in payload or ("command" in payload and "tool_name" not in payload):
        return "grok-build-window"
    if payload.get("tool_name") == "apply_patch" or "turn_id" in payload:
        return "codex"
    return "claude"


def _extract_request(payload: dict[str, Any], harness_override: str = "auto") -> tuple[str, str, dict[str, Any], str]:
    """Return (protocol, tool_name, args, cwd)."""
    protocol = detect_protocol(payload, harness_override)
    cwd = str(payload.get("cwd") or payload.get("workspace_roots", [""])[0] if isinstance(payload.get("workspace_roots"), list) and payload.get("workspace_roots") else payload.get("cwd") or "")

    if protocol == "antigravity":
        tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        return protocol, str(tc.get("name") or ""), tc.get("args") if isinstance(tc.get("args"), dict) else {}, cwd

    if protocol == "windsurf":
        action = str(payload.get("agent_action_name") or payload.get("tool_name") or "")
        info = payload.get("tool_info") if isinstance(payload.get("tool_info"), dict) else payload
        return protocol, action, info, cwd

    if protocol == "copilot":
        tname = str(payload.get("toolName") or payload.get("tool_name") or "")
        targs = payload.get("toolArgs") if isinstance(payload.get("toolArgs"), dict) else payload.get("tool_input")
        if isinstance(targs, str):
            try:
                targs = json.loads(targs)
            except json.JSONDecodeError:
                targs = {"raw": targs}
        return protocol, tname, targs if isinstance(targs, dict) else {}, cwd

    if protocol == "grok-build-window":
        if "tool_name" in payload:
            targs = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
            return protocol, str(payload.get("tool_name") or ""), targs, cwd
        if "command" in payload:
            return protocol, "beforeShellExecution", {"command": payload["command"]}, cwd
        if "file_path" in payload or "path" in payload:
            return protocol, "edit", payload, cwd

    # Claude Code, Codex CLI, Gemini CLI, OpenCode share tool_name + tool_input
    tname = str(payload.get("tool_name") or "")
    targs = payload.get("tool_input")
    if isinstance(targs, str):
        targs = {"patch": targs}
    return protocol, tname, targs if isinstance(targs, dict) else {}, cwd


def extract_patch_paths(patch_text: str) -> list[str]:
    """Extract all target file paths from Codex `apply_patch` or unified diff payloads."""
    found: list[str] = []
    for rx in PATCH_FILE_HEADER_RES:
        for m in rx.finditer(patch_text):
            p = m.group(1).strip()
            if p and p != "/dev/null" and p not in found:
                found.append(p)
    return found


def _extract_target_paths(tool_lower: str, args: dict[str, Any], cwd: str) -> list[str]:
    paths: list[str] = []
    for key in ("Path", "TargetFile", "file_path", "filePath", "path", "target_file", "filename"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            paths.append(normalize_rel_path(val, cwd))

    # Extract paths embedded inside Codex apply_patch / unified diff strings
    if tool_lower in {"apply_patch", "patch_file"} or any(k in args for k in ("patch", "input", "diff")):
        for key in ("patch", "input", "diff", "raw", "content"):
            val = args.get(key)
            if isinstance(val, str):
                for raw_p in extract_patch_paths(val):
                    norm = normalize_rel_path(raw_p, cwd)
                    if norm and norm not in paths:
                        paths.append(norm)
    return paths


def _extract_command(args: dict[str, Any]) -> str:
    for key in ("CommandLine", "command_line", "command", "cmd"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _decision_for_mode(mode: str) -> str:
    return "deny" if mode == "strict" else "force_ask"


def _format_response(protocol: str, decision: str, reason: str | None = None) -> tuple[dict[str, Any], int]:
    """Return `(stdout_json_dict, exit_code)` formatted natively for the target harness."""
    is_allow = decision == "allow"

    if protocol in {"antigravity", "opencode"}:
        out: dict[str, Any] = {"decision": decision}
        if reason:
            out["reason"] = reason
        return out, 0

    if protocol == "claude":
        claude_map = {"allow": "allow", "deny": "deny", "ask": "ask", "force_ask": "ask"}
        out_claude: dict[str, Any] = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": claude_map.get(decision, "ask"),
            }
        }
        if reason:
            out_claude["hookSpecificOutput"]["permissionDecisionReason"] = reason
        return out_claude, 0

    if protocol == "codex":
        if is_allow:
            return {"decision": "allow"}, 0
        # Codex PreToolUse natively enforces `block` (with reason fed back to agent)
        codex_reason = reason or "[test-safety-net] Action blocked by test-safety-net guardrail."
        if decision == "force_ask":
            codex_reason += " (Human approval required: switch via `./scripts/mode_switch.sh spec` for intentional test edits.)"
        return {"decision": "block", "reason": codex_reason}, 0

    if protocol in {"grok-build-window", "cursor"}:
        gb_map = {"allow": "allow", "deny": "deny", "ask": "ask", "force_ask": "ask"}
        out_gb: dict[str, Any] = {"permission": gb_map.get(decision, "ask")}
        if reason:
            out_gb["user_message"] = reason
            out_gb["agent_message"] = reason
        return out_gb, 0

    if protocol == "gemini":
        if is_allow:
            return {"decision": "allow"}, 0
        gem_reason = reason or "[test-safety-net] Action blocked by test-safety-net guardrail."
        if decision == "force_ask":
            gem_reason += " (Switch via `./scripts/mode_switch.sh spec` for human-approved test edits.)"
        return {"decision": "deny", "reason": gem_reason, "systemMessage": gem_reason}, 0

    if protocol == "copilot":
        cop_map = {"allow": "allow", "deny": "deny", "ask": "ask", "force_ask": "ask"}
        out_cop: dict[str, Any] = {"permissionDecision": cop_map.get(decision, "ask")}
        if reason:
            out_cop["permissionDecisionReason"] = reason
        return out_cop, 0

    if protocol == "windsurf":
        if is_allow:
            return {}, 0
        # Windsurf Cascade blocks when hook exits with code 2 and writes reason to stderr
        return {"decision": "deny", "reason": reason or "Blocked by test-safety-net"}, 2

    return {"decision": decision, **({"reason": reason} if reason else {})}, 0


def evaluate_hook_payload_ex(
    payload: dict[str, Any],
    mode_override: str | None = None,
    config_override: dict[str, Any] | None = None,
    harness_override: str = "auto",
) -> tuple[dict[str, Any], int]:
    """Pure decision engine returning `(formatted_response, exit_code)`."""
    protocol, tool_name, args, cwd = _extract_request(payload, harness_override)
    config = config_override if config_override is not None else load_config(cwd or None)
    mode = (mode_override or read_mode(cwd or None, config)).lower()
    if mode not in {"impl", "strict", "spec"}:
        mode = "impl"

    tool_lower = tool_name.lower()
    is_write_tool = tool_lower in WRITE_TOOL_NAMES
    is_cmd_tool = tool_lower in CMD_TOOL_NAMES

    if is_write_tool:
        rel_paths = _extract_target_paths(tool_lower, args, cwd)
        for rel_path in rel_paths:
            if is_guardrail_meta_path(rel_path, config):
                dec = _decision_for_mode(mode)
                return _format_response(
                    protocol,
                    dec,
                    f"[test-safety-net:{mode}] Guardrail/CI/config file modification requires human approval: {rel_path}",
                )
        for rel_path in rel_paths:
            if mode in {"impl", "strict"} and is_protected_test_path(rel_path, config):
                dec = _decision_for_mode(mode)
                return _format_response(
                    protocol,
                    dec,
                    f"[test-safety-net:{mode}] Modifying test/snapshot '{rel_path}' is gated to prevent test tampering. Approve only for legitimate spec updates or Bug Ratchet additions.",
                )
        for rel_path in rel_paths:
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


def evaluate_hook_payload(
    payload: dict[str, Any],
    mode_override: str | None = None,
    config_override: dict[str, Any] | None = None,
    harness_override: str = "auto",
) -> dict[str, Any]:
    """Backwards-compatible wrapper returning only the formatted response dict."""
    resp, _ = evaluate_hook_payload_ex(
        payload,
        mode_override=mode_override,
        config_override=config_override,
        harness_override=harness_override,
    )
    return resp


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Multi-harness PreToolUse test-protection guard")
    parser.add_argument("--harness", choices=SUPPORTED_HARNESSES, default="auto")
    parser.add_argument("--exit-code-2", action="store_true", help="Exit with code 2 on block/deny")
    args = parser.parse_args(argv)

    raw = sys.stdin.read().strip()
    if not raw:
        resp, code = _format_response(
            "antigravity" if args.harness == "auto" else args.harness,
            "allow",
        )
        if resp:
            print(json.dumps(resp))
        return code

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        target = "antigravity" if args.harness == "auto" else args.harness
        resp, code = _format_response(
            target,
            "force_ask",
            "[test-safety-net] Unparseable hook stdin payload; requesting human approval.",
        )
        if code == 2:
            print(resp.get("reason", "Unparseable payload"), file=sys.stderr)
            return 2
        print(json.dumps(resp, ensure_ascii=False))
        return code

    resp, code = evaluate_hook_payload_ex(payload, harness_override=args.harness)
    if code == 2:
        print(resp.get("reason", "Blocked by test-safety-net"), file=sys.stderr)
        return 2
    if args.exit_code_2 and resp.get("decision") in {"block", "deny"}:
        print(resp.get("reason", "Blocked by test-safety-net"), file=sys.stderr)
        return 2
    if resp:
        print(json.dumps(resp, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
