#!/usr/bin/env python3
"""Flaky test tracker & 72-hour auto-quarantine manager (JUnit XML + TAP).

Language-agnostic: works with ANY language whose test runner emits JUnit XML or
Test Anything Protocol (TAP). Detects tests that both PASS and FAIL on the same
Git commit SHA and tracks a configurable SLA (default 72h).
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def extract_test_outcomes(xml_text: str) -> dict[str, str]:
    """Parse JUnit XML into `classname::name` -> `pass` | `fail` | `skip`."""
    root = ET.fromstring(xml_text)
    outcomes: dict[str, str] = {}
    for tc in root.iter("testcase"):
        cls = tc.attrib.get("classname", "").strip()
        name = tc.attrib.get("name", "").strip()
        test_id = f"{cls}::{name}" if cls else name
        if not test_id:
            continue
        if tc.find("failure") is not None or tc.find("error") is not None:
            outcomes[test_id] = "fail"
        elif tc.find("skipped") is not None:
            outcomes[test_id] = "skip"
        else:
            outcomes[test_id] = "pass"
    return outcomes


def extract_tap_outcomes(tap_text: str) -> dict[str, str]:
    """Parse universal TAP output into `test_id` -> `pass` | `fail` | `skip`."""
    outcomes: dict[str, str] = {}
    line_re = re.compile(r"^(not ok|ok)\s*(\d+)?\s*(?:-\s*)?(.*)$")
    auto_idx = 0
    for line in tap_text.splitlines():
        m = line_re.match(line.strip())
        if not m:
            continue
        auto_idx += 1
        status_str, num, desc = m.group(1), m.group(2), m.group(3).strip()
        skip = bool(re.search(r"#\s*skip\b", desc, re.IGNORECASE))
        clean_desc = re.split(r"\s+#\s+", desc, maxsplit=1)[0].strip()
        test_id = clean_desc or f"tap_case_{num or auto_idx}"
        if skip:
            outcomes[test_id] = "skip"
        elif status_str == "not ok":
            outcomes[test_id] = "fail"
        else:
            outcomes[test_id] = "pass"
    return outcomes


def ingest_run(
    state: dict[str, Any],
    commit: str,
    outcomes: dict[str, str],
    now: datetime,
) -> tuple[dict[str, Any], list[str]]:
    new_state: dict[str, Any] = {
        "history": dict(state.get("history", {})),
        "quarantined": dict(state.get("quarantined", {})),
    }
    commit_hist: dict[str, list[str]] = {
        k: list(v) for k, v in new_state["history"].get(commit, {}).items()
    }
    newly_quarantined: list[str] = []

    for test_id, status in outcomes.items():
        if status == "skip":
            continue
        seen = commit_hist.setdefault(test_id, [])
        if status not in seen:
            seen.append(status)
        if "pass" in seen and "fail" in seen and test_id not in new_state["quarantined"]:
            new_state["quarantined"][test_id] = {
                "commit": commit,
                "quarantined_at": now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                "reason": f"Observed both pass and fail on commit {commit}",
            }
            newly_quarantined.append(test_id)

    new_state["history"][commit] = commit_hist
    if len(new_state["history"]) > 20:
        keep_keys = list(new_state["history"].keys())[-20:]
        new_state["history"] = {k: new_state["history"][k] for k in keep_keys}

    return new_state, sorted(newly_quarantined)


def find_overdue(state: dict[str, Any], now: datetime, sla_hours: int = 72) -> list[dict[str, Any]]:
    overdue: list[dict[str, Any]] = []
    threshold = timedelta(hours=sla_hours)
    for test_id, meta in sorted(state.get("quarantined", {}).items()):
        q_at = parse_iso(meta["quarantined_at"])
        age = now.astimezone(timezone.utc) - q_at
        if age >= threshold:
            overdue.append(
                {
                    "test_id": test_id,
                    "commit": meta["commit"],
                    "quarantined_at": meta["quarantined_at"],
                    "age_hours": round(age.total_seconds() / 3600.0, 1),
                }
            )
    return overdue


def unquarantine(state: dict[str, Any], test_id: str) -> tuple[dict[str, Any], bool]:
    new_state = {
        "history": dict(state.get("history", {})),
        "quarantined": dict(state.get("quarantined", {})),
    }
    existed = test_id in new_state["quarantined"]
    new_state["quarantined"].pop(test_id, None)
    return new_state, existed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Language-agnostic flaky test 72h auto-quarantine tracker")
    parser.add_argument("--state", default=".safety-net/quarantine.json", help="Quarantine state file")
    parser.add_argument("--now", default="", help="Override UTC timestamp (ISO8601)")
    parser.add_argument("--sla-hours", type=int, default=72, help="Max quarantine SLA hours")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ing = sub.add_parser("ingest", help="Ingest a JUnit XML or TAP run for a commit")
    p_ing.add_argument("--commit", required=True)
    src = p_ing.add_mutually_exclusive_group(required=True)
    src.add_argument("--junit", help="JUnit XML report path")
    src.add_argument("--tap", help="TAP report path")

    p_rep = sub.add_parser("report", help="Print quarantine status and SLA violations")
    p_rep.add_argument("--format", choices=("markdown", "json"), default="markdown")

    p_rel = sub.add_parser("release", help="Remove a 200x-verified fixed test from quarantine")
    p_rel.add_argument("--test-id", required=True)

    args = parser.parse_args(argv)
    now = parse_iso(args.now) if args.now else datetime.now(timezone.utc)
    state_path = Path(args.state)
    state: dict[str, Any] = (
        json.loads(state_path.read_text(encoding="utf-8"))
        if state_path.is_file()
        else {"history": {}, "quarantined": {}}
    )

    if args.cmd == "ingest":
        if args.junit:
            outcomes = extract_test_outcomes(Path(args.junit).read_text(encoding="utf-8"))
        else:
            outcomes = extract_tap_outcomes(Path(args.tap).read_text(encoding="utf-8"))
        state, newly = ingest_run(state, args.commit, outcomes, now)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        overdue = find_overdue(state, now, args.sla_hours)
        print(
            json.dumps(
                {
                    "ingested_tests": len(outcomes),
                    "newly_quarantined": newly,
                    "total_quarantined": len(state["quarantined"]),
                    "overdue_sla": overdue,
                },
                indent=2,
            )
        )
        return 2 if overdue else 0

    if args.cmd == "release":
        state, existed = unquarantine(state, args.test_id)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Released '{args.test_id}' from quarantine." if existed else f"'{args.test_id}' was not quarantined.")
        return 0

    overdue = find_overdue(state, now, args.sla_hours)
    if args.format == "json":
        print(json.dumps({"quarantined": state["quarantined"], "overdue_sla": overdue}, indent=2))
    else:
        print(f"# Quarantine Report (SLA: {args.sla_hours}h)")
        print(f"- Active quarantined tests: {len(state['quarantined'])}")
        print(f"- Overdue SLA violations: {len(overdue)}")
        for item in overdue:
            print(f"  - OVERDUE ({item['age_hours']}h): `{item['test_id']}` (commit `{item['commit']}`)")
    return 2 if overdue else 0


if __name__ == "__main__":
    raise SystemExit(main())
