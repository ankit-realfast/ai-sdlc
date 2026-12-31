"""Metric sources for bands/*.yaml. Each prints [{"t": ..., "value": ...}] as JSON."""
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone


def gh(*args):
    result = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def hours(start, end):
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / 3600


def daily(pairs):
    days = defaultdict(list)
    for stamp, value in pairs:
        days[stamp[:10]].append(value)
    return [{"t": day, "value": sum(v) / len(v)} for day, v in sorted(days.items())]


def ci_test_failure_rate(workflow="Harness"):
    runs = gh("run", "list", "--workflow", workflow, "--limit", "1000", "--json", "createdAt,conclusion")
    return daily((r["createdAt"], r["conclusion"] == "failure") for r in runs if r["conclusion"] in ("success", "failure"))


def pr_cycle_time():
    prs = gh("pr", "list", "--state", "merged", "--limit", "500", "--json", "createdAt,mergedAt")
    return daily((p["mergedAt"], hours(p["createdAt"], p["mergedAt"])) for p in prs)


def prometheus(query, step="6h"):
    now = int(time.time())
    args = urllib.parse.urlencode({"query": query, "start": now - 30 * 86400, "end": now, "step": step})
    with urllib.request.urlopen(f"{os.environ['PROMETHEUS_URL'].rstrip('/')}/api/v1/query_range?{args}", timeout=30) as r:
        series = json.load(r)["data"]["result"]
    return [{"t": datetime.fromtimestamp(t, timezone.utc).isoformat(), "value": float(v)}
            for t, v in (series[0]["values"] if series else [])]


if __name__ == "__main__":
    source = {"ci_test_failure_rate": ci_test_failure_rate, "pr_cycle_time": pr_cycle_time, "prometheus": prometheus}
    print(json.dumps(source[sys.argv[1]](*sys.argv[2:])))
