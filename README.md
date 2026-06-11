# Uptime Sheriff

Dependency-free endpoint monitor with SLO reporting and incident summaries.

Uptime Sheriff checks HTTP endpoints from a YAML-like config, records latency,
tracks failures, and emits concise reports for cron jobs, CI, or Telegram bots.
It is intentionally small enough to run on cheap VPS boxes.

## Features

- HTTP/HTTPS checks using Python stdlib
- Timeout, status-code, and substring assertions
- JSONL history file
- SLO report over recent checks
- Incident summary generation
- Cron-friendly non-zero exit on failures
- No dependencies

## Quick start

Create `checks.txt`:

```text
# name url expected_status contains timeout_seconds
homepage https://example.com 200 Example 5
api https://api.example.com/health 200 ok 3
```

Run:

```bash
python uptime_sheriff.py checks.txt --history uptime.jsonl
python uptime_sheriff.py checks.txt --report --window 24h
```

## Config format

Whitespace-separated fields:

```text
name url expected_status contains timeout_seconds
```

Use `-` for no substring assertion.

## License

MIT
