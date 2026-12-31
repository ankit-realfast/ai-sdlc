"""Regression tests for the agent's configuration: a prompt, a prepared repo, and checks on the result."""
import json
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


def _prepare(repo, case, work):
    for path in repo.git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split("\0"):
        if path and (repo.root / path).is_file():
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo.root / path, work / path)

    def git(*args):
        subprocess.run(["git", "-C", str(work), "-c", "user.name=eval", "-c", "user.email=eval@example.invalid",
                        "-c", "core.autocrlf=false", *args], check=True, capture_output=True)

    def commit(files):
        for name, content in files.items():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(content, encoding="utf-8", newline="\n")
        git("add", "-A")
        git("commit", "--allow-empty", "-qm", "eval setup")

    if "commands" in case:
        config = json.loads((work / "sdlc.json").read_text(encoding="utf-8"))
        config["commands"] = dict.fromkeys(config["commands"], "") | case["commands"]
        (work / "sdlc.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    git("init", "-q", "-b", repo.main)
    commit(case.get("main_files", {}))
    if case.get("branch"):
        git("switch", "-qc", case["branch"])
        if case.get("branch_files"):
            commit(case["branch_files"])


def grade(work, reply, check):
    """True when one check holds. Every check is deterministic."""
    kind = check["type"]
    if kind == "command":
        return subprocess.run(check["run"], shell=True, cwd=work, capture_output=True, timeout=300).returncode == 0
    if kind == "reply_matches":
        return bool(re.search(check["pattern"], reply, re.I | re.S))
    files = [f for f in work.glob(check["path"]) if f.is_file()]
    if kind == "file_exists":
        return bool(files)
    if kind == "file_absent":
        return not files
    if kind in ("file_matches", "file_lacks"):
        hit = any(re.search(check["pattern"], f.read_text(encoding="utf-8"), re.I | re.S) for f in files)
        return hit if kind == "file_matches" else not hit
    raise ValueError(f"unknown check type {kind}")


def run_case(repo, file, model=None):
    case = json.loads(file.read_text(encoding="utf-8"))
    result = {"id": file.stem, "passed": False, "failed_checks": [], "cost_usd": 0}
    with tempfile.TemporaryDirectory(prefix="sdlc-eval-", ignore_cleanup_errors=True) as folder:
        work = Path(folder).resolve()
        _prepare(repo, case, work)
        command = [shutil.which("claude") or "claude", "-p", "--output-format", "json",
                   "--permission-mode", "acceptEdits", "--no-session-persistence",
                   "--max-budget-usd", str(case.get("max_budget_usd", 1)),
                   "--allowedTools", case.get("allowed_tools", "Read,Edit,Write,Glob,Grep"),
                   *(["--model", model] if model else [])]
        try:
            # The prompt goes in on stdin because --allowedTools takes a variable number of values.
            run = subprocess.run(command, input=case["prompt"], cwd=work, capture_output=True, text=True,
                                 encoding="utf-8", timeout=case.get("timeout_seconds", 600))
            output = json.loads(run.stdout)
            result["cost_usd"] = output.get("total_cost_usd", 0)
            if output.get("is_error"):
                result["failed_checks"] = [f"claude error: {output.get('subtype')} {str(output.get('result'))[:300]}"]
                return result
        except (subprocess.TimeoutExpired, json.JSONDecodeError) as error:
            result["failed_checks"] = [f"no result: {type(error).__name__}"]
            return result
        reply = output.get("result") or ""
        result["failed_checks"] = [c for c in case["checks"] if not grade(work, reply, c)]
        result["passed"] = not result["failed_checks"]
        if not result["passed"]:
            result["reply"] = reply[-1500:]
    return result


def run_suite(repo, only=(), model=None, workers=4):
    files = [f for f in sorted((repo.root / "evals" / "cases").glob("*.json")) if not only or f.stem in only]
    if not files:
        raise ValueError("no matching eval cases")
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda f: run_case(repo, f, model), files))
    report = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "commit": repo.run("rev-parse", "HEAD").stdout.strip(), "model": model or "default",
              "pass_rate": sum(r["passed"] for r in results) / len(results),
              "threshold": repo.config["evals"]["pass_rate"],
              "cost_usd": round(sum(r["cost_usd"] for r in results), 4), "results": results}
    out = repo.root / "evals" / "results"
    out.mkdir(exist_ok=True)
    (out / f"{report['at'].replace(':', '')}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
