"""Hermetic L1 tests for scripts/check_anti_cheat.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_anti_cheat as ac


class CheckAntiCheatTests(unittest.TestCase):
    def test_detects_sleep_retry_port_and_tmp_in_tests(self) -> None:
        sample = "\n".join(
            [
                "import time",
                "def test_bad():",
                "    time.sleep(2)",
                "    addr = '127.0.0.1:8080'",
                "    path = '/tmp/shared_state.json'",
                "    retries: 3",
            ]
        )
        findings = ac.scan_text("tests/test_api.py", sample)
        rules = {f.rule for f in findings}
        self.assertEqual(
            rules,
            {
                "hard-sleep-in-test",
                "hardcoded-port-in-test",
                "shared-tmp-path-in-test",
                "retry-mask-in-test",
            },
        )

    def test_detects_early_exit_and_env_special_case_in_prod_lib(self) -> None:
        sample = "\n".join(
            [
                "import os, sys",
                "def compute(x):",
                "    if os.getenv('PYTEST_CURRENT_TEST'): return 42",
                "    sys.exit(0)",
            ]
        )
        findings = ac.scan_text("src/pricing.py", sample)
        rules = {f.rule for f in findings}
        self.assertEqual(rules, {"test-env-special-case", "early-exit-zero-in-lib"})

    def test_allows_exit_in_main_cli_and_explicit_allow_marker(self) -> None:
        self.assertEqual(ac.scan_text("cmd/server/main.go", "os.Exit(0)"), [])
        self.assertEqual(
            ac.scan_text("src/lib.py", "sys.exit(0)  # safety-net:allow justified"),
            [],
        )

    def test_junit_count_floor_boundary_n_minus_1_n_n_plus_1(self) -> None:
        def make_xml(passed: int, skipped: int = 0, failed: int = 0) -> str:
            cases = [f'<testcase classname="s" name="p{i}"/>' for i in range(passed)]
            cases += [f'<testcase classname="s" name="sk{i}"><skipped/></testcase>' for i in range(skipped)]
            cases += [f'<testcase classname="s" name="f{i}"><failure/></testcase>' for i in range(failed)]
            return f"<testsuite>{''.join(cases)}</testsuite>"

        # Threshold N = 10: test 9 (fail), 10 (pass), 11 (pass)
        s9 = ac.parse_junit_xml_text(make_xml(9))
        self.assertEqual([f.rule for f in ac.check_junit_gate(s9, min_tests=10)], ["junit-count-regression"])

        s10 = ac.parse_junit_xml_text(make_xml(10))
        self.assertEqual(ac.check_junit_gate(s10, min_tests=10), [])

        s11 = ac.parse_junit_xml_text(make_xml(11))
        self.assertEqual(ac.check_junit_gate(s11, min_tests=10), [])

        # Skipped tests do not count toward executed floor and trigger unauthorized-skip
        s_skip = ac.parse_junit_xml_text(make_xml(9, skipped=2))
        self.assertEqual(s_skip.executed, 9)
        rules = {f.rule for f in ac.check_junit_gate(s_skip, min_tests=10, allow_skipped=1)}
        self.assertEqual(rules, {"junit-count-regression", "junit-unauthorized-skip"})

        # Failed test triggers junit-red
        s_fail = ac.parse_junit_xml_text(make_xml(10, failed=1))
        self.assertEqual([f.rule for f in ac.check_junit_gate(s_fail, min_tests=10)], ["junit-red"])


if __name__ == "__main__":
    unittest.main()
