"""Hermetic L1 tests covering ALL mainstream Agent Harness protocols in guard_test_readonly.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import guard_test_readonly as guard


class MultiHarnessProtocolTests(unittest.TestCase):
    def test_codex_apply_patch_multi_file_and_bash_interception(self) -> None:
        patch_touching_test = (
            "*** Begin Patch\n"
            "*** Update File: src/billing.rs\n"
            "@@\n-let x = 1;\n+let x = 2;\n"
            "*** Update File: tests/billing_test.rs\n"
            "@@\n-assert_eq!(x, 1);\n+assert_eq!(x, 2);\n"
            "*** End Patch\n"
        )
        codex_payload = {
            "session_id": "s1",
            "turn_id": "t1",
            "cwd": "/repo",
            "hook_event_name": "PreToolUse",
            "tool_name": "apply_patch",
            "tool_input": {"patch": patch_touching_test},
        }
        resp, code = guard.evaluate_hook_payload_ex(codex_payload, mode_override="impl")
        self.assertEqual(code, 0)
        self.assertEqual(resp["decision"], "block")
        self.assertIn("tests/billing_test.rs", resp["reason"])

        # Pure src patch is allowed in impl mode
        src_only_patch = "*** Begin Patch\n*** Update File: src/billing.rs\n@@\n+let y = 3;\n*** End Patch\n"
        ok_payload = {
            "turn_id": "t2",
            "cwd": "/repo",
            "hook_event_name": "PreToolUse",
            "tool_name": "apply_patch",
            "tool_input": {"patch": src_only_patch},
        }
        resp_ok, code_ok = guard.evaluate_hook_payload_ex(ok_payload, mode_override="impl")
        self.assertEqual((resp_ok["decision"], code_ok), ("allow", 0))

        # Codex Bash snapshot update is blocked
        bash_payload = {
            "turn_id": "t3",
            "cwd": "/repo",
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "npx vitest run -u"},
        }
        self.assertEqual(guard.evaluate_hook_payload(bash_payload, mode_override="impl")["decision"], "block")

    def test_grok_build_agents_window_and_terminal_ui_protocols(self) -> None:
        # 1. Grok Build Agents Window (Cursor compatibility: beforeShellExecution / preToolUse)
        shell_payload = {
            "conversation_id": "conv-1",
            "command": "cargo insta accept",
            "cwd": "/repo",
        }
        resp = guard.evaluate_hook_payload(shell_payload, mode_override="impl", harness_override="grok-build")
        self.assertEqual(resp["permission"], "ask")
        self.assertIn("user_message", resp)
        self.assertIn("agent_message", resp)

        write_payload = {
            "conversation_id": "conv-1",
            "tool_name": "Write",
            "tool_input": {"file_path": "/repo/src/order.test.ts"},
            "cwd": "/repo",
        }
        self.assertEqual(
            guard.evaluate_hook_payload(write_payload, mode_override="strict", harness_override="grok-build")[
                "permission"
            ],
            "deny",
        )

        # 2. Grok Build Terminal UI (.grok/hooks/*.json PascalCase PreToolUse)
        tui_payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "tool_input": {"file_path": "/repo/tests/billing_test.go"},
            "cwd": "/repo",
        }
        resp_tui = guard.evaluate_hook_payload(tui_payload, mode_override="impl", harness_override="grok-build")
        self.assertEqual(resp_tui["hookSpecificOutput"]["permissionDecision"], "ask")

        # Protecting .grok/ meta config directory from tampering
        meta_payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {"file_path": "/repo/.grok/hooks/test-safety-net.json"},
            "cwd": "/repo",
        }
        self.assertEqual(
            guard.evaluate_hook_payload(meta_payload, mode_override="strict", harness_override="grok-build")[
                "hookSpecificOutput"
            ]["permissionDecision"],
            "deny",
        )

    def test_gemini_cli_before_tool_protocol(self) -> None:
        payload = {
            "session_id": "g1",
            "hook_event_name": "BeforeTool",
            "tool_name": "replace",
            "tool_input": {"file_path": "/repo/tests/test_core.py"},
            "cwd": "/repo",
        }
        resp, code = guard.evaluate_hook_payload_ex(payload, mode_override="impl")
        self.assertEqual(code, 0)
        self.assertEqual(resp["decision"], "deny")
        self.assertIn("systemMessage", resp)

    def test_github_copilot_pre_tool_use_protocol(self) -> None:
        payload = {
            "sessionId": "cp-1",
            "cwd": "/repo",
            "toolName": "edit",
            "toolArgs": {"path": "/repo/tests/api_test.go"},
        }
        resp = guard.evaluate_hook_payload(payload, mode_override="impl")
        self.assertEqual(resp["permissionDecision"], "ask")
        self.assertIn("permissionDecisionReason", resp)

        cmd_payload = {
            "sessionId": "cp-1",
            "cwd": "/repo",
            "toolName": "powershell",
            "toolArgs": {"command": "pytest --snapshot-update"},
        }
        self.assertEqual(guard.evaluate_hook_payload(cmd_payload, mode_override="strict")["permissionDecision"], "deny")

    def test_windsurf_cascade_exits_2_on_block_and_0_on_allow(self) -> None:
        block_payload = {
            "agent_action_name": "pre_write_code",
            "tool_info": {"file_path": "/repo/tests/parser_test.zig"},
            "cwd": "/repo",
        }
        resp, code = guard.evaluate_hook_payload_ex(block_payload, mode_override="impl")
        self.assertEqual(code, 2)
        self.assertIn("tests/parser_test.zig", resp["reason"])

        cmd_block = {
            "agent_action_name": "pre_run_command",
            "tool_info": {"command_line": "sed -i 's/1/2/' tests/a_test.py"},
            "cwd": "/repo",
        }
        _, code_cmd = guard.evaluate_hook_payload_ex(cmd_block, mode_override="impl")
        self.assertEqual(code_cmd, 2)

        allow_payload = {
            "agent_action_name": "pre_write_code",
            "tool_info": {"file_path": "/repo/src/parser.zig"},
            "cwd": "/repo",
        }
        _, code_ok = guard.evaluate_hook_payload_ex(allow_payload, mode_override="impl")
        self.assertEqual(code_ok, 0)

    def test_opencode_explicit_harness_bridge(self) -> None:
        payload = {
            "tool_name": "write",
            "tool_input": {"file_path": "/repo/tests/unit.spec.ts"},
            "cwd": "/repo",
        }
        resp, code = guard.evaluate_hook_payload_ex(payload, mode_override="impl", harness_override="opencode")
        self.assertEqual((resp["decision"], code), ("force_ask", 0))


if __name__ == "__main__":
    unittest.main()
