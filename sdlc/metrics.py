"""The playbook's measures, read from git, the audit log and (when available) GitHub."""
import json
import re
from collections import Counter
from datetime import datetime
from statistics import median

from sdlc import artifacts
from sdlc.repo import frontmatter
from sdlc.sources import gh


def _commits(repo, path):
    """Commit times on main that touched path, oldest first."""
    out = repo.run("log", "--reverse", "--format=%cI", repo.main_ref, "--", path).stdout.split()
    return [datetime.fromisoformat(t) for t in out]


def _hours(delta):
    return delta.total_seconds() / 3600


def _median(values):
    return round(median(values), 2) if values else None


def _share(hits, total):
    return round(hits / total, 3) if total else None


def from_git(repo):
    lead, design, intent_churn, spec_churn, breach = [], [], 0, 0, []
    for change in artifacts.changes(repo):
        intent, spec, plan = (_commits(repo, artifacts.path(change, k)) for k in ("intent", "spec", "plan"))
        meta = frontmatter(repo.show(repo.main_ref, artifacts.path(change, "intent")))
        if intent and meta.get("started"):
            lead.append(_hours(intent[0] - datetime.fromisoformat(meta["started"])))
        if intent and meta.get("breached_at"):
            breach.append(_hours(intent[0] - datetime.fromisoformat(meta["breached_at"])))
        if intent and spec:
            design.append(_hours(spec[0] - intent[0]))
            intent_churn += sum(t > spec[0] for t in intent)
        if spec and plan:
            spec_churn += sum(t > plan[0] for t in spec)
    return {
        "plan.hours_conversation_to_intent": _median(lead),
        "plan.intent_edits_after_spec": intent_churn,
        "design.hours_intent_to_spec": _median(design),
        "design.spec_edits_after_plan": spec_churn,
        "build.claude_md_revisions": len(_commits(repo, "CLAUDE.md")),
        "build.skill_revisions": len(_commits(repo, ".claude/skills")),
        "test.eval_cases": len(list((repo.root / "evals" / "cases").glob("*.json"))),
        "maintain.hours_breach_to_intent": _median(breach),
    }


def from_audit(repo):
    log = repo.root / ".sdlc" / "audit.jsonl"
    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
    verdicts = Counter(e.get("verdict") for e in entries if e.get("event") == "decision")
    return {
        "deploy.gate_decisions": dict(verdicts),
        "deploy.median_gate_wait_seconds": _median([e["waited_seconds"] for e in entries if "waited_seconds" in e]),
        "test.stops_blocked_unverified": sum(e.get("event") == "stop" and e.get("verdict") == "deny" for e in entries),
    }


def from_github():
    prs = gh("pr", "list", "--state", "all", "--limit", "300", "--json",
             "number,state,headRefName,createdAt,mergedAt,reviews,comments,body")
    prs = [p for p in prs if p["state"] != "OPEN"]
    merged = [p for p in prs if p["state"] == "MERGED"]
    intents = [p for p in prs if p["headRefName"].startswith("intent/")]
    code = [p for p in merged if re.match(r"(worktree-)?(change|fix)/", p["headRefName"])]
    rework = [sum(r["state"] == "CHANGES_REQUESTED" for r in p["reviews"]) for p in code]

    def first_review(pr):
        times = [r["submittedAt"] for r in pr["reviews"] if r.get("submittedAt")]
        times += [c["createdAt"] for c in pr["comments"] if "<!-- sdlc-review" in c["body"]]
        return _hours(datetime.fromisoformat(min(times)) - datetime.fromisoformat(pr["createdAt"])) if times else None

    def runs(workflow, *fields):
        return gh("run", "list", "--workflow", workflow, "--limit", "300", "--json", ",".join(fields))

    first_run = {}
    for r in sorted(runs("Harness", "headBranch", "createdAt", "conclusion"), key=lambda r: r["createdAt"]):
        if r["conclusion"] in ("success", "failure"):
            first_run.setdefault(r["headBranch"], r["conclusion"])
    first_run = {b: c for b, c in first_run.items() if re.match(r"(worktree-)?(change|fix)/", b)}
    deploys = [r for r in runs("Deploy", "createdAt", "conclusion", "displayTitle") if "production" in r["displayTitle"]]
    done = [r for r in deploys if r["conclusion"] in ("success", "failure")]
    tally = Counter()
    for p in merged:
        for c in p["comments"]:
            for severity, count in re.findall(r"(\w+)=(\d+)", (re.search(r"<!-- sdlc-review (.*?)-->", c["body"]) or [""])[0]):
                tally[severity] += int(count)
    return {
        "plan.intent_survival_rate": _share(sum(p["state"] == "MERGED" for p in intents), len(intents)),
        "build.first_pass_merge_share": _share(rework.count(0), len(rework)),
        "build.rework_cycles_per_change": round(sum(rework) / len(rework), 2) if rework else None,
        "build.median_hours_pr_open_to_merge": _median(
            [_hours(datetime.fromisoformat(p["mergedAt"]) - datetime.fromisoformat(p["createdAt"])) for p in code]),
        "test.first_pass_ci_rate": _share(list(first_run.values()).count("success"), len(first_run)),
        "deploy.median_hours_to_first_review": _median([h for h in map(first_review, merged) if h is not None]),
        "deploy.review_findings_before_merge": dict(tally),
        "deploy.production_deploys": len(done),
        "deploy.production_deploy_failure_rate": _share(sum(r["conclusion"] == "failure" for r in done), len(done)),
    }


def collect(repo, github=True):
    result = {**(from_git(repo) if repo.main_ref else {}), **from_audit(repo)}
    if github:
        try:
            result.update(from_github())
        except (RuntimeError, OSError) as error:
            result["github"] = f"unavailable: {error}"
    return dict(sorted(result.items()))
