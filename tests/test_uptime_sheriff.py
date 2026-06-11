from datetime import timedelta
from pathlib import Path

from uptime_sheriff import Check, append_history, load_history, parse_checks, parse_window


def test_parse_checks(tmp_path: Path):
    cfg = tmp_path / "checks.txt"
    cfg.write_text("home https://example.com 200 Example 3\napi https://x.test 204 - 1\n")
    checks = parse_checks(cfg)
    assert checks[0] == Check("home", "https://example.com", 200, "Example", 3.0)
    assert checks[1].contains is None


def test_parse_window():
    assert parse_window("30m") == timedelta(minutes=30)
    assert parse_window("2h") == timedelta(hours=2)
    assert parse_window("7d") == timedelta(days=7)


def test_history_roundtrip(tmp_path: Path):
    from uptime_sheriff import CheckResult
    path = tmp_path / "hist.jsonl"
    append_history(path, [CheckResult("home", "https://example.com", True, 200, 123, None, "2099-01-01T00:00:00+00:00")])
    rows = load_history(path, timedelta(days=99999))
    assert rows[0]["name"] == "home"
    assert rows[0]["ok"] is True
