"""Hermetic L1 tests for universal/niche language support, TAP/DOT protocols, and .safety-net/config.json."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ast_dag_planner as planner
import check_anti_cheat as ac
import guard_test_readonly as guard
import init_config as init_cfg
import quarantine_tracker as qt


class UniversalLanguageSupportTests(unittest.TestCase):
    def test_niche_language_test_paths_and_snapshot_cmds_guarded_by_default(self) -> None:
        for niche_test in (
            "/repo/src/parser_test.zig",
            "/repo/test/billing_test.exs",
            "/repo/spec/order_spec.rb",
            "/repo/test/LedgerSpec.hs",
            "/repo/test/Vault.t.sol",
            "/repo/Tests/CoreTests.swift",
            "/repo/src/test/kotlin/OrderTest.kt",
        ):
            payload = {"toolCall": {"name": "edit_file", "args": {"Path": niche_test}}, "cwd": "/repo"}
            self.assertEqual(
                guard.evaluate_hook_payload(payload, mode_override="impl")["decision"],
                "force_ask",
                msg=f"expected force_ask for niche test path {niche_test}",
            )

        for snap_cmd in ("dune promote", "zig build test --bless", "mytool --update-goldens"):
            payload = {"toolCall": {"name": "run_command", "args": {"CommandLine": snap_cmd}}, "cwd": "/repo"}
            self.assertEqual(guard.evaluate_hook_payload(payload, mode_override="impl")["decision"], "force_ask")

    def test_user_config_globs_and_custom_patterns_win(self) -> None:
        custom_cfg = {
            "language": "my-dsl",
            "mode": "impl",
            "paths": {
                "test_globs": ["checks/**/*.dsl"],
                "src_globs": ["rules/**/*.dsl"],
                "snapshot_globs": ["baselines/**"],
                "extra_protected_globs": ["Makefile.lock"],
            },
            "rules": {
                "custom_snapshot_update_patterns": [r"\bmy-dsl\s+bless\b"],
                "custom_sleep_patterns": [r"\bpause_ms\s*\("],
                "custom_exit_zero_patterns": [r"\bhalt_ok\s*\(\)"],
            },
        }
        p_check = {"toolCall": {"name": "write_file", "args": {"Path": "/repo/checks/math.dsl"}}, "cwd": "/repo"}
        self.assertEqual(guard.evaluate_hook_payload(p_check, config_override=custom_cfg)["decision"], "force_ask")

        p_meta = {"toolCall": {"name": "edit_file", "args": {"Path": "/repo/Makefile.lock"}}, "cwd": "/repo"}
        self.assertEqual(guard.evaluate_hook_payload(p_meta, config_override=custom_cfg)["decision"], "force_ask")

        p_cmd = {"toolCall": {"name": "run_command", "args": {"CommandLine": "my-dsl bless all"}}, "cwd": "/repo"}
        self.assertEqual(guard.evaluate_hook_payload(p_cmd, config_override=custom_cfg)["decision"], "force_ask")

        # Anti-cheat scanner honors custom test_globs and custom regexes on arbitrary extensions
        self.assertEqual(
            {f.rule for f in ac.scan_text("checks/math.dsl", "pause_ms(500)", config=custom_cfg)},
            {"custom-sleep-in-test"},
        )
        self.assertEqual(
            {f.rule for f in ac.scan_text("rules/math.dsl", "halt_ok()", config=custom_cfg)},
            {"custom-exit-zero-in-lib"},
        )

    def test_niche_languages_anti_cheat_zig_and_elixir(self) -> None:
        zig_test = "test \"x\" { std.time.sleep(1000); }"
        self.assertEqual({f.rule for f in ac.scan_text("src/foo_test.zig", zig_test)}, {"hard-sleep-in-test"})

        zig_lib = "pub fn calc() void { std.process.exit(0); }"
        self.assertEqual({f.rule for f in ac.scan_text("src/foo.zig", zig_lib)}, {"early-exit-zero-in-lib"})

        ex_test = "test \"t\" do Process.sleep(100) end"
        self.assertEqual({f.rule for f in ac.scan_text("test/foo_test.exs", ex_test)}, {"hard-sleep-in-test"})

    def test_tap_report_parsing_for_anti_cheat_and_quarantine(self) -> None:
        tap_pass = "TAP version 13\n1..3\nok 1 - parse_header\nok 2 - parse_body\nok 3 - parse_footer # SKIP pending\n"
        summary = ac.parse_tap_text(tap_pass)
        self.assertEqual((summary.total, summary.executed, summary.skipped, summary.failures), (3, 2, 1, 0))
        self.assertEqual(ac.check_run_gate(summary, min_tests=2, allow_skipped=1), [])

        tap_fail = "1..2\nok 1 - parse_header\nnot ok 2 - parse_body\n"
        t0 = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
        state, newly1 = qt.ingest_run({"history": {}, "quarantined": {}}, "sha1", qt.extract_tap_outcomes(tap_pass), t0)
        self.assertEqual(newly1, [])
        state, newly2 = qt.ingest_run(state, "sha1", qt.extract_tap_outcomes(tap_fail), t0)
        self.assertEqual(newly2, ["parse_body"])

    def test_niche_call_graph_zig_elixir_gleam_and_dot_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "core.zig").write_text(
                "pub fn leaf(x: i32) i32 { return x + 1; }\npub fn entry(x: i32) i32 { return leaf(x); }\n",
                encoding="utf-8",
            )
            (root / "app.gleam").write_text(
                "pub fn base() { 1 }\npub fn top() { base() }\n",
                encoding="utf-8",
            )
            g = planner.extract_combined_graph(root)
            self.assertIn("core.zig::leaf", g["core.zig::entry"])
            self.assertIn("app.gleam::base", g["app.gleam::top"])

        dot = 'digraph G {\n  "mod_a" -> "mod_b";\n  "mod_b" -> "mod_a";\n  "mod_b" -> "leaf";\n}\n'
        plan = planner.build_bottom_up_waves(planner.parse_dot_graph(dot))
        self.assertEqual(plan["cycle_count"], 1)
        self.assertEqual(plan["waves"][0]["units"][0]["nodes"], ["leaf"])
        self.assertEqual(plan["waves"][1]["units"][0]["nodes"], ["mod_a", "mod_b"])

    def test_init_config_auto_detect_and_custom_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.zig").write_text("", encoding="utf-8")
            self.assertEqual(init_cfg.detect_repo_language(root), "zig")
            cfg = init_cfg.build_config("zig", l1_test="just zig-test")
            self.assertEqual(cfg["commands"]["l1_test"], "just zig-test")
            self.assertEqual(cfg["mode"], "impl")


if __name__ == "__main__":
    unittest.main()
