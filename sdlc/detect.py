"""Deterministic control bands. No model runs here; the tier decides what Claude may do next."""
import json
import statistics
import subprocess
from datetime import datetime, timedelta

RECENT = 8          # points tested against the baseline, so a drift cannot hide inside it
MIN_BASELINE = 20
READ_ONLY = ("Read", "Grep", "Glob", "Bash(gh run view", "Bash(gh run list", "Bash(gh pr view", "Bash(gh pr list",
             "Bash(git log", "Bash(git show", "Bash(git diff")


def evaluate(points, window_days=30, bad="up", min_sigma=0.0):
    """points: [{"t": ISO time, "value": number}] oldest first. Returns tier 0-3 with its evidence."""
    points = sorted(points, key=lambda p: datetime.fromisoformat(p["t"]))
    if points:
        cutoff = datetime.fromisoformat(points[-1]["t"]) - timedelta(days=window_days)
        points = [p for p in points if datetime.fromisoformat(p["t"]) >= cutoff]
    values = [float(p["value"]) for p in points]
    baseline, recent = values[:-RECENT], values[-RECENT:]
    if len(baseline) < MIN_BASELINE:
        return {"tier": 0, "rule": f"not enough data ({len(baseline)} of {MIN_BASELINE} baseline points)"}
    mean, sigma = statistics.fmean(baseline), max(statistics.pstdev(baseline), min_sigma)
    if sigma == 0:
        sigma = 1e-9
    result = {"mean": round(mean, 6), "sigma": round(sigma, 6), "value": values[-1], "at": points[-1]["t"]}

    def beyond(count, last, limit):
        return any(sum(sign * (v - mean) / sigma > limit for v in recent[-last:]) >= count for sign in signs)

    signs = {"up": (1,), "down": (-1,), "both": (1, -1)}[bad]
    # Western Electric rules. The run rules catch slow drift that never spikes.
    for tier, rule, hit in [
        (3, "1 point beyond 3 sigma", beyond(1, 1, 3)),
        (2, "2 of 3 points beyond 2 sigma", beyond(2, 3, 2)),
        (2, "4 of 5 points beyond 1 sigma", beyond(4, 5, 1)),
        (2, "8 points in a row on one side of the mean", beyond(8, 8, 0)),
        (2, "1 point beyond 2 sigma", beyond(1, 1, 2)),
        (1, "1 point beyond 1 sigma", beyond(1, 1, 1)),
    ]:
        if hit:
            return {"tier": tier, "rule": rule, **result}
    return {"tier": 0, "rule": "within band", **result}


def load(path):
    import yaml  # only the monitor needs PyYAML

    band = yaml.safe_load(path.read_text(encoding="utf-8"))
    if band.get("rules") != "western_electric":
        raise ValueError(f"{path.name}: rules must be western_electric")
    diagnose = band["tiers"]["2sigma"].get("tools", "")
    for tool in filter(None, (t.strip() for t in diagnose.split(","))):
        if not tool.startswith(READ_ONLY):
            raise ValueError(f"{path.name}: 2sigma is read-only, so it may not use {tool}")
    return band


def check(repo, path):
    band = load(path)
    output = subprocess.run(band["source"], shell=True, cwd=repo.root, capture_output=True, text=True, encoding="utf-8")
    if output.returncode:
        raise RuntimeError(f"{path.name}: source failed: {output.stderr.strip()[-500:]}")
    days = int(str(band["baseline"]).removeprefix("rolling_").removesuffix("d"))
    found = evaluate(json.loads(output.stdout), days, band.get("bad", "up"), float(band.get("min_sigma", 0)))
    action = band["tiers"].get(f"{found['tier']}sigma", {"action": "none"}) if found["tier"] else {"action": "none"}
    return {"metric": band["metric"], "band": path.name, **found, **action}
