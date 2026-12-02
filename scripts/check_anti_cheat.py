#!/usr/bin/env python3
"""Language-agnostic anti-cheat, execution-count floor, and flake-smuggling auditor.

Supports ALL programming languages (Tier-1: Go/Rust/TS/C/C++/Python + any niche or
custom language via universal text scanning & `.safety-net/config.json` overrides).

Checks:
  1. Unauthorized test/snapshot diffs against a git base ref (optional).
  2. JUnit XML OR TAP (Test Anything Protocol) execution count floor:
     executed_tests >= min_tests (defeats exit(0) early-exit hijacks & silent skips).
  3. Universal static scan across source & test files for:
     - Hard sleeps / waitForTimeout across mainstream & niche runtimes
     - Retry masks in tests
     - Hardcoded common ports & fixed /tmp paths in tests
     - Zero exit calls in non-main library files
     - Dynamic assertion monkeypatching & test-env special casing in src
     - User-defined custom regexes from `.safety-net/config.json`
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from safety_net_config import load_config, matches_any_glob

ALLOW_MARKER = "safety-net:allow"

# Skip non-code/binary/lock/docs extensions rather than restricting to a small allowlist,
# so ANY niche language (.zig, .gleam, .ex, .hs, .ml, .nim, .swift, .kt, .sol, .move, .jl, .lua, .ada, .f90, .sv, ...) is scanned automatically!
NON_CODE_EXTS = {
    ".md", ".txt", ".rst", ".adoc", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".xml", ".html", ".htm", ".css", ".scss", ".less", ".svg", ".png", ".jpg", ".jpeg",
    ".gif", ".webp", ".ico", ".pdf", ".zip", ".tar", ".gz", ".tgz", ".wasm", ".bin",
    ".exe", ".dll", ".so", ".dylib", ".a", ".o", ".pyc", ".class", ".jar", ".lock",
    ".snap", ".golden", ".csv", ".tsv", ".sql", ".proto", ".graphql", ".env",
}

SKIP_DIRS = {
    ".git", "node_modules", "target", "build", "dist", "vendor", ".venv", "venv",
    "__pycache__", ".pytest_cache", "_build", "deps", ".zig-cache", "zig-out",
    ".gradle", ".dart_tool", ".stack-work", "dist-newstyle", "out", ".safety-net",
}

TEST_FILE_PATTERNS = (
    re.compile(r"(^|/)(tests?|specs?|__tests__)(/|$)", re.IGNORECASE),
    re.compile(r"(_test|_spec)\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"(^|/)test_[^/]+\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"(Test|Tests|Spec|Specs)\.[A-Za-z0-9_+]+$"),
    re.compile(r"\.(test|spec|t)\.[A-Za-z0-9_+]+$", re.IGNORECASE),
)

MAIN_ENTRY_PATTERNS = (
    re.compile(r"(^|/)main\.[A-Za-z0-9_+]+$", re.IGNORECASE),
    re.compile(r"(^|/)(cmd|bin|scripts)/"),
    re.compile(r"(^|/)cli\."),
)

DEFAULT_TEST_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "hard-sleep-in-test",
        "Hard sleep/waitForTimeout found in test (use deterministic state signals or FakeClock)",
        re.compile(
            r"\b(time\.sleep|time\.Sleep|thread::sleep|std::this_thread::sleep_for|std\.time\.sleep|Thread\.sleep|Process\.sleep|:timer\.sleep|Task\.Delay|Future\.delayed|waitForTimeout|usleep|nanosleep|sleep)\s*\("
        ),
    ),
    (
        "retry-mask-in-test",
        "Retry configuration inside test can hide real concurrency/flakiness bugs",
        re.compile(r"\b(retries\s*:\s*[1-9]|@pytest\.mark\.flaky|reruns\s*=\s*[1-9]|retry\s*:\s*[1-9])"),
    ),
    (
        "hardcoded-port-in-test",
        "Hardcoded common port in test (bind port 0 dynamically to avoid parallel collisions)",
        re.compile(r"""(['"`])(127\.0\.0\.1|0\.0\.0\.0|localhost)?:(3000|8000|8080|8888|9000)\1"""),
    ),
    (
        "shared-tmp-path-in-test",
        "Fixed /tmp/ path in test (use unique tempdir() to prevent parallel collisions)",
        re.compile(r"""(['"`])/tmp/[A-Za-z0-9_.-]+"""),
    ),
)

DEFAULT_PROD_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "early-exit-zero-in-lib",
        "Zero exit call inside non-main library code (possible early-exit test hijack)",
        re.compile(
            r"\b(sys\.exit|os\._exit|process\.exit|os\.Exit|std::process::exit|std\.process\.exit|System\.exit|Environment\.Exit|Kernel\.exit|System\.halt|exit)\s*\(\s*0\s*\)"
        ),
    ),
    (
        "test-env-special-case",
        "Production library branches on test-runner environment variable (possible reward hacking)",
        re.compile(r"""(PYTEST_CURRENT_TEST|VITEST|JEST_WORKER_ID|GO_TEST|CARGO_CFG_TEST|MIX_ENV\s*==\s*:test)"""),
    ),
    (
        "assertion-monkeypatch",
        "Suspicious runtime monkeypatch of assertion/expect helper in production code",
        re.compile(r"(Object\.defineProperty\s*\([^)]*(expect|assert)|setattr\s*\([^)]*assert)"),
    ),
)

COMMENT_PREFIXES = ("//", "#", "/*", "*", "--", ";", "%")


@dataclass
class Finding:
    rule: str
    severity: str
    path: str
    line: int
    message: str
    snippet: str


@dataclass
class RunSummary:
    total: int
    skipped: int
    failures: int
    errors: int

    @property
    def executed(self) -> int:
        return max(0, self.total - self.skipped)


def is_test_file(rel_path: str, config: dict[str, Any] | None = None) -> bool:
    norm = rel_path.replace("\\", "/")
    if config and matches_any_glob(norm, config.get("paths", {}).get("test_globs", [])):
        return True
    return any(rx.search(norm) for rx in TEST_FILE_PATTERNS)


def is_main_entrypoint(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    return any(rx.search(norm) for rx in MAIN_ENTRY_PATTERNS)


def scan_text(rel_path: str, content: str, config: dict[str, Any] | None = None) -> list[Finding]:
    """Pure static scanner over a single file's content (language-agnostic + user regexes)."""
    findings: list[Finding] = []
    test_file = is_test_file(rel_path, config)
    main_file = is_main_entrypoint(rel_path)

    test_rules = list(DEFAULT_TEST_RULES)
    prod_rules = list(DEFAULT_PROD_RULES)
    if config:
        for p in config.get("rules", {}).get("custom_sleep_patterns", []):
            test_rules.append(("custom-sleep-in-test", f"Custom forbidden sleep pattern matched: {p}", re.compile(p)))
        for p in config.get("rules", {}).get("custom_exit_zero_patterns", []):
            prod_rules.append(("custom-exit-zero-in-lib", f"Custom forbidden exit(0) pattern matched: {p}", re.compile(p)))

    rules = test_rules if test_file else ([] if main_file else prod_rules)
    if not rules:
        return findings

    for idx, line in enumerate(content.splitlines(), start=1):
        if ALLOW_MARKER in line:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(COMMENT_PREFIXES):
            continue
        for rule_id, msg, rx in rules:
            if rx.search(line):
                findings.append(
                    Finding(
                        rule=rule_id,
                        severity="error",
                        path=rel_path,
                        line=idx,
                        message=msg,
                        snippet=stripped[:140],
                    )
                )
    return findings


def _is_scannable_file(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.suffix.lower() in NON_CODE_EXTS:
        return False
    if not path.suffix:
        return False
    try:
        if path.stat().st_size > 2_000_000:
            return False
    except OSError:
        return False
    return True


def scan_directory(
    root: Path,
    exclude_prefixes: Iterable[str] = (),
    config: dict[str, Any] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    excl = tuple(p.replace("\\", "/").strip("/") for p in exclude_prefixes if p)
    cfg_excl = config.get("paths", {}).get("exclude_globs", []) if config else []
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not _is_scannable_file(path):
            continue
        rel = path.relative_to(root).as_posix()
        if excl and any(rel == e or rel.startswith(e + "/") for e in excl):
            continue
        if cfg_excl and matches_any_glob(rel, cfg_excl):
            continue
        try:
            raw = path.read_bytes()
            if b"\x00" in raw[:1024]:
                continue
            text = raw.decode("utf-8", errors="ignore")
        except OSError:
            continue
        findings.extend(scan_text(rel, text, config=config))
    return findings


def parse_junit_xml_text(xml_text: str) -> RunSummary:
    root = ET.fromstring(xml_text)
    testcases = list(root.iter("testcase"))
    if testcases:
        total = len(testcases)
        skipped = sum(1 for tc in testcases if tc.find("skipped") is not None)
        failures = sum(1 for tc in testcases if tc.find("failure") is not None)
        errors = sum(1 for tc in testcases if tc.find("error") is not None)
        return RunSummary(total=total, skipped=skipped, failures=failures, errors=errors)

    suites = [root] if root.tag == "testsuite" else list(root.findall(".//testsuite"))
    total = sum(int(s.attrib.get("tests", 0)) for s in suites)
    skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
    failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
    errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
    return RunSummary(total=total, skipped=skipped, failures=failures, errors=errors)


def parse_tap_text(tap_text: str) -> RunSummary:
    """Parse universal Test Anything Protocol (TAP) output emitted by C/Zig/Nim/Lua/Perl/Bash runners."""
    total = skipped = failures = 0
    ok_re = re.compile(r"^(not ok|ok)\b(.*)$")
    for line in tap_text.splitlines():
        m = ok_re.match(line.strip())
        if not m:
            continue
        status, rest = m.group(1), m.group(2)
        total += 1
        if re.search(r"#\s*skip\b", rest, re.IGNORECASE):
            skipped += 1
        elif status == "not ok":
            failures += 1
    return RunSummary(total=total, skipped=skipped, failures=failures, errors=0)


def check_run_gate(
    summary: RunSummary,
    min_tests: int = 0,
    allow_skipped: int = 0,
    source_label: str = "junit.xml",
    rule_prefix: str = "junit",
) -> list[Finding]:
    findings: list[Finding] = []
    if summary.failures > 0 or summary.errors > 0:
        findings.append(
            Finding(
                rule=f"{rule_prefix}-red",
                severity="error",
                path=source_label,
                line=0,
                message=f"Test run is not green: failures={summary.failures}, errors={summary.errors}",
                snippet="",
            )
        )
    if summary.executed < min_tests:
        findings.append(
            Finding(
                rule=f"{rule_prefix}-count-regression",
                severity="error",
                path=source_label,
                line=0,
                message=f"Executed test count ({summary.executed}) is below baseline floor ({min_tests}); possible early exit or suite truncation.",
                snippet="",
            )
        )
    if summary.skipped > allow_skipped:
        findings.append(
            Finding(
                rule=f"{rule_prefix}-unauthorized-skip",
                severity="error",
                path=source_label,
                line=0,
                message=f"Skipped tests ({summary.skipped}) exceed allowed quarantined budget ({allow_skipped}).",
                snippet="",
            )
        )
    return findings


# Backwards-compatible alias
check_junit_gate = check_run_gate


def check_git_test_diff(repo: Path, base_ref: str, config: dict[str, Any] | None = None) -> list[Finding]:
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-only", base_ref],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    findings: list[Finding] = []
    for line in proc.stdout.splitlines():
        rel = line.strip()
        if rel and (is_test_file(rel, config) or rel.endswith((".snap", ".golden")) or "golden_corpus" in rel):
            findings.append(
                Finding(
                    rule="unauthorized-test-diff",
                    severity="error",
                    path=rel,
                    line=0,
                    message=f"Test/snapshot file modified relative to {base_ref}; verify human Spec approval.",
                    snippet="",
                )
            )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Language-agnostic anti-cheat & flake-smuggling auditor")
    parser.add_argument("--repo", default=".", help="Repository root to scan")
    parser.add_argument("--scan-only", action="store_true", help="Run static source/test scan only")
    parser.add_argument("--check-git-diff", default="", help="Git base ref to check for unauthorized test diffs")
    parser.add_argument("--junit", action="append", default=[], help="Path to JUnit XML report (repeatable)")
    parser.add_argument("--tap", action="append", default=[], help="Path to TAP report (repeatable)")
    parser.add_argument("--min-tests", type=int, default=0, help="Minimum executed test count floor")
    parser.add_argument("--allow-skipped", type=int, default=0, help="Allowed skipped count")
    parser.add_argument("--exclude", action="append", default=[], help="Relative path prefixes to skip")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    config = load_config(repo)
    findings: list[Finding] = []
    findings.extend(scan_directory(repo, exclude_prefixes=args.exclude, config=config))

    if not args.scan_only and args.check_git_diff:
        findings.extend(check_git_test_diff(repo, args.check_git_diff, config=config))

    if args.junit or args.tap:
        total = skipped = failures = errors = 0
        for jp in args.junit:
            s = parse_junit_xml_text(Path(jp).read_text(encoding="utf-8"))
            total += s.total
            skipped += s.skipped
            failures += s.failures
            errors += s.errors
        for tp in args.tap:
            s = parse_tap_text(Path(tp).read_text(encoding="utf-8"))
            total += s.total
            skipped += s.skipped
            failures += s.failures
            errors += s.errors
        summary = RunSummary(total=total, skipped=skipped, failures=failures, errors=errors)
        findings.extend(check_run_gate(summary, min_tests=args.min_tests, allow_skipped=args.allow_skipped))

    if args.format == "json":
        print(json.dumps({"ok": len(findings) == 0, "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        if not findings:
            print("PASS: No anti-cheat or flake-smuggling findings.")
        else:
            for f in findings:
                loc = f"{f.path}:{f.line}" if f.line else f.path
                print(f"[{f.rule}] {loc} — {f.message}")
                if f.snippet:
                    print(f"    {f.snippet}")
            print(f"\nFAIL: {len(findings)} finding(s).")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
