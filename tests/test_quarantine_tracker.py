"""Hermetic L1 tests for scripts/quarantine_tracker.py (injected virtual clock)."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import quarantine_tracker as qt


class QuarantineTrackerTests(unittest.TestCase):
    def test_same_commit_pass_and_fail_triggers_quarantine(self) -> None:
        t0 = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
        state = {"history": {}, "quarantined": {}}

        state, newly1 = qt.ingest_run(state, "abc123", {"suite::t_stable": "pass", "suite::t_flake": "pass"}, t0)
        self.assertEqual(newly1, [])
        self.assertEqual(state["quarantined"], {})

        state, newly2 = qt.ingest_run(
            state,
            "abc123",
            {"suite::t_stable": "pass", "suite::t_flake": "fail"},
            t0 + timedelta(minutes=5),
        )
        self.assertEqual(newly2, ["suite::t_flake"])
        self.assertIn("suite::t_flake", state["quarantined"])
        self.assertNotIn("suite::t_stable", state["quarantined"])

    def test_72h_sla_boundary_71_72_73_hours(self) -> None:
        t0 = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
        state = {
            "history": {},
            "quarantined": {
                "suite::t_flake": {
                    "commit": "abc123",
                    "quarantined_at": "2026-12-01T00:00:00Z",
                    "reason": "flake",
                }
            },
        }
        # 71h59m -> not overdue; 72h00m -> overdue; 73h00m -> overdue
        self.assertEqual(qt.find_overdue(state, t0 + timedelta(hours=71, minutes=59), sla_hours=72), [])
        self.assertEqual(len(qt.find_overdue(state, t0 + timedelta(hours=72), sla_hours=72)), 1)
        overdue = qt.find_overdue(state, t0 + timedelta(hours=73), sla_hours=72)
        self.assertEqual(overdue[0]["age_hours"], 73.0)

    def test_release_unquarantines_cleanly(self) -> None:
        state = {
            "history": {},
            "quarantined": {"suite::t_flake": {"commit": "c1", "quarantined_at": "2026-12-01T00:00:00Z"}},
        }
        state, existed = qt.unquarantine(state, "suite::t_flake")
        self.assertTrue(existed)
        self.assertEqual(state["quarantined"], {})

        state, existed_again = qt.unquarantine(state, "suite::t_flake")
        self.assertFalse(existed_again)

    def test_extract_junit_outcomes(self) -> None:
        xml = """
        <testsuites>
          <testsuite name="core">
            <testcase classname="a.b" name="ok"/>
            <testcase classname="a.b" name="bad"><failure message="boom"/></testcase>
            <testcase classname="a.b" name="sk"><skipped/></testcase>
          </testsuite>
        </testsuites>
        """
        self.assertEqual(
            qt.extract_test_outcomes(xml),
            {"a.b::ok": "pass", "a.b::bad": "fail", "a.b::sk": "skip"},
        )


if __name__ == "__main__":
    unittest.main()
