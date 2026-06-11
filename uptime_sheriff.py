#!/usr/bin/env python3
"""Small dependency-free HTTP uptime monitor."""

from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass(frozen=True)
class Check:
    name: str
    url: str
    expected_status: int = 200
    contains: str | None = None
    timeout: float = 5.0


@dataclass(frozen=True)
class CheckResult:
    name: str
    url: str
    ok: bool
    status: int | None
    latency_ms: int
    error: str | None
    checked_at: str


def parse_checks(path: Path) -> list[Check]:
    checks: list[Check] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=4)
        if len(parts) < 2:
            raise ValueError(f"Invalid check line {lineno}: {raw}")
        name, url = parts[0], parts[1]
        status = int(parts[2]) if len(parts) >= 3 else 200
        contains = None if len(parts) < 4 or parts[3] == "-" else parts[3]
        timeout = float(parts[4]) if len(parts) >= 5 else 5.0
        checks.append(Check(name, url, status, contains, timeout))
    return checks


def run_check(check: Check) -> CheckResult:
    started = time.perf_counter()
    checked_at = datetime.now(timezone.utc).isoformat()
    status: int | None = None
    error: str | None = None
    ok = False
    try:
        request = urllib.request.Request(check.url, headers={"User-Agent": "uptime-sheriff/1.0"})
        context = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=check.timeout, context=context) as response:
            body = response.read(512_000).decode("utf-8", errors="replace")
            status = response.status
            ok = status == check.expected_status and (check.contains is None or check.contains in body)
            if status != check.expected_status:
                error = f"expected status {check.expected_status}, got {status}"
            elif check.contains is not None and check.contains not in body:
                error = f"missing substring {check.contains!r}"
    except urllib.error.HTTPError as exc:
        status = exc.code
        error = f"http error {exc.code}"
    except Exception as exc:  # network errors are intentionally summarized
        error = f"{type(exc).__name__}: {exc}"
    latency_ms = int((time.perf_counter() - started) * 1000)
    return CheckResult(check.name, check.url, ok, status, latency_ms, error, checked_at)


def append_history(path: Path, results: list[CheckResult]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        for result in results:
            handle.write(json.dumps(asdict(result), sort_keys=True) + "\n")


def load_history(path: Path, window: timedelta) -> list[dict]:
    if not path.exists():
        return []
    cutoff = datetime.now(timezone.utc) - window
    rows = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        row = json.loads(raw)
        checked_at = datetime.fromisoformat(row["checked_at"])
        if checked_at >= cutoff:
            rows.append(row)
    return rows


def parse_window(value: str) -> timedelta:
    unit = value[-1].lower()
    amount = int(value[:-1])
    if unit == "m":
        return timedelta(minutes=amount)
    if unit == "h":
        return timedelta(hours=amount)
    if unit == "d":
        return timedelta(days=amount)
    raise ValueError("Window must end with m, h, or d")


def print_results(results: list[CheckResult]) -> None:
    for result in results:
        icon = "OK" if result.ok else "FAIL"
        detail = f"status={result.status}" if result.status is not None else result.error
        print(f"{icon} {result.name} {result.latency_ms}ms {detail}")


def print_slo_report(rows: list[dict]) -> None:
    if not rows:
        print("No history rows in window")
        return
    by_name: dict[str, list[dict]] = {}
    for row in rows:
        by_name.setdefault(row["name"], []).append(row)
    for name, items in sorted(by_name.items()):
        ok_count = sum(1 for item in items if item["ok"])
        availability = ok_count / len(items) * 100
        latencies = sorted(item["latency_ms"] for item in items)
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
        failures = len(items) - ok_count
        print(f"{name}: {availability:.2f}% availability, p95={p95}ms, failures={failures}/{len(items)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Dependency-free endpoint monitor")
    parser.add_argument("checks", type=Path, help="Checks config file")
    parser.add_argument("--history", type=Path, default=Path("uptime-history.jsonl"))
    parser.add_argument("--report", action="store_true", help="Print SLO report instead of running checks")
    parser.add_argument("--window", default="24h", help="Report window: 30m, 24h, 7d")
    args = parser.parse_args()
    if args.report:
        print_slo_report(load_history(args.history, parse_window(args.window)))
        return 0
    checks = parse_checks(args.checks)
    results = [run_check(check) for check in checks]
    append_history(args.history, results)
    print_results(results)
    return 0 if all(result.ok for result in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
