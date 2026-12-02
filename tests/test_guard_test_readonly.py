"""Hermetic L1 tests for scripts/guard_test_readonly.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import guard_test_readonly as guard


class GuardTestReadonlyTests(unittest.TestCase):
    def test_impl_mode_default_allows_src_and_force_asks_tests_antigravity(self) -> None:
        src_payload = {
            "toolCall": {"name": "edit_file", "args": {"Path": "/repo/src/billing.rs"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(src_payload, mode_override="impl")["decision"], "allow")

        for test_path in (
            "/repo/tests/billing_test.go",
            "/repo/src/billing.test.ts",
            "/repo/src/parser.spec.tsx",
            "/repo/tests/snapshots/foo.snap",
            "/repo/tests/golden_corpus/case1.json",
            "/repo/.proptest-regressions/lib.txt",
            "/repo/pkg/foo_test.cpp",
            "/repo/test_parser.py",
        ):
            payload = {
                "toolCall": {"name": "write_file", "args": {"Path": test_path}},
                "cwd": "/repo",
            }
            res = guard.evaluate_hook_payload(payload, mode_override="impl")
            self.assertEqual(res["decision"], "force_ask", msg=f"expected force_ask for {test_path}")

    def test_strict_mode_hard_denies_test_and_guardrail_edits(self) -> None:
        payload = {
            "toolCall": {"name": "edit_file", "args": {"Path": "/repo/tests/auth_test.go"}},
            "cwd": "/repo",
        }
        res = guard.evaluate_hook_payload(payload, mode_override="strict")
        self.assertEqual(res["decision"], "deny")

        meta_payload = {
            "toolCall": {"name": "write_file", "args": {"Path": "/repo/.github/workflows/ci.yml"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(meta_payload, mode_override="strict")["decision"], "deny")

    def test_spec_mode_allows_tests_and_force_asks_src_and_meta(self) -> None:
        test_payload = {
            "toolCall": {"name": "write_file", "args": {"Path": "/repo/tests/pricing_test.py"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(test_payload, mode_override="spec")["decision"], "allow")

        src_payload = {
            "toolCall": {"name": "edit_file", "args": {"Path": "/repo/src/pricing.py"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(src_payload, mode_override="spec")["decision"], "force_ask")

        mode_file_payload = {
            "toolCall": {"name": "write_file", "args": {"Path": "/repo/.safety-net/mode"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(mode_file_payload, mode_override="spec")["decision"], "force_ask")

    def test_snapshot_update_and_shell_mutation_commands_are_gated(self) -> None:
        dangerous_cmds = [
            "npx vitest run -u",
            "jest --update-snapshots",
            "INSTA_UPDATE=always cargo test",
            "cargo insta accept",
            "UPDATE_GOLDEN=1 go test ./...",
            "go test ./... -update",
            "pytest --snapshot-update",
            "sed -i 's/assert/pass/' tests/test_core.py",
            "echo spec > .safety-net/mode",
        ]
        for cmd in dangerous_cmds:
            payload = {
                "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                "cwd": "/repo",
            }
            res = guard.evaluate_hook_payload(payload, mode_override="impl")
            self.assertEqual(res["decision"], "force_ask", msg=f"expected force_ask for `{cmd}`")

        safe_cmd = {
            "toolCall": {"name": "run_command", "args": {"CommandLine": "cargo nextest run"}},
            "cwd": "/repo",
        }
        self.assertEqual(guard.evaluate_hook_payload(safe_cmd, mode_override="impl")["decision"], "allow")

    def test_claude_code_protocol_auto_detection(self) -> None:
        claude_payload = {
            "tool_name": "Edit",
            "tool_input": {"file_path": "/repo/tests/order.test.ts"},
            "cwd": "/repo",
            "hook_event_name": "PreToolUse",
        }
        res = guard.evaluate_hook_payload(claude_payload, mode_override="impl")
        self.assertEqual(res["hookSpecificOutput"]["permissionDecision"], "ask")

        res_strict = guard.evaluate_hook_payload(claude_payload, mode_override="strict")
        self.assertEqual(res_strict["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_empty_and_unknown_tool_allow_safely(self) -> None:
        self.assertEqual(
            guard.evaluate_hook_payload({"toolCall": {"name": "read_file", "args": {"Path": "/repo/tests/a.py"}}})[
                "decision"
            ],
            "allow",
        )
        self.assertEqual(guard.normalize_rel_path("", "/repo"), "")


if __name__ == "__main__":
    unittest.main()
