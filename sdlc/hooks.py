"""Claude Code hook handlers. Decisions come from sdlc.gates; this file only translates and logs."""
import hashlib
import json
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from sdlc import artifacts, gates
from sdlc.repo import Repo, matches
from sdlc.verify import run_all

MAX_STOP_BLOCKS = 5


def _repo_for(path):
    """The governed repository containing path, or None. Uses the file's own worktree, not the session's."""
    folder = Path(path)
    while not folder.is_dir():
        folder = folder.parent
    try:
        repo = Repo(folder)
    except RuntimeError:
        return None
    return repo if (repo.root / "sdlc.json").is_file() else None


def _relative(repo, cwd, path):
    if re.match(r"/[a-zA-Z]/", path) and sys.platform == "win32":  # Git Bash: /c/x -> c:/x
        path = f"{path[1]}:{path[2:]}"
    try:
        return (Path(cwd) / Path(path).expanduser()).resolve().relative_to(repo.root).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None


def audit(repo, event, kind, **fields):
    entry = {"at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
             "session": event.get("session_id"), "call": event.get("tool_use_id"),
             "tool": event.get("tool_name"), "branch": repo.branch, "event": kind, **fields}
    if gates.find_secrets(entry.get("target", "")):
        entry["target"] = "[redacted]"
    log = repo.root / ".sdlc" / "audit.jsonl"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry) + "\n")


def emit(payload):
    print(json.dumps(payload))


def pre_tool(event):
    tool, args, cwd = event["tool_name"], event["tool_input"], event["cwd"]
    file = args.get("file_path") or args.get("notebook_path")
    if tool in ("Edit", "Write", "NotebookEdit"):
        target = str(Path(cwd) / file)
        repo = _repo_for(target)
        if not repo:
            return
        rel = _relative(repo, cwd, target)
        secrets = gates.find_secrets("\n".join(str(args.get(k, "")) for k in ("content", "new_string", "new_source")))
        decision = (gates.Decision("deny", f"This would write a {secrets[0]} into {rel}. Read it from the environment "
                                           "or a secret store.") if secrets else gates.check_edit(repo, rel))
        target = rel
    else:
        repo = _repo_for(cwd)
        if not repo:
            return
        if tool.startswith("mcp__deploy__"):
            decision = gates.check_deploy(repo, tool.rsplit("__", 1)[1], args.get("environment", ""), args.get("version", ""))
            target = json.dumps(args)
        else:
            target = args.get("command", "")
            decision = gates.check_shell(repo, target, lambda p: _relative(repo, cwd, p))
    audit(repo, event, "decision", target=target[:300], verdict=decision.verdict, reason=decision.reason)
    if decision.verdict != "allow":
        emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.verdict,
                                     "permissionDecisionReason": f"[SDLC gate] {decision.reason}"}})


def post_tool(event):
    tool, cwd = event["tool_name"], event["cwd"]
    if tool == "ExitPlanMode":
        repo = _repo_for(cwd)
        if repo and repo.change_id:
            audit(repo, event, "plan_accepted", target=repo.change_id)
            emit({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
                  f"The engineer accepted this plan. The build gate opens once it is saved as "
                  f"{artifacts.path(repo.change_id, 'plan')} in the template's format and committed."}})
        return
    file = event["tool_input"].get("file_path")
    repo = _repo_for(Path(cwd) / file if file else cwd)
    if not repo:
        return
    _log_wait(repo, event)
    if not file or tool not in ("Edit", "Write") or not Path(file).is_file():
        return
    rel = _relative(repo, cwd, file)
    if not rel or not matches(rel, repo.config["source_paths"] + repo.config["test_paths"]):
        return
    for name in ("format_file", "lint_file"):
        template = repo.config["commands"].get(name)
        if not template:
            continue
        argv = [part.replace("{file}", rel) for part in shlex.split(template)]
        result = subprocess.run(argv, cwd=repo.root, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=50, stdin=subprocess.DEVNULL)
        if result.returncode:
            emit({"decision": "block", "reason": f"{name} failed on {rel}:\n{(result.stdout + result.stderr)[-3000:]}"})
            return


def _log_wait(repo, event):
    """When a call that needed approval has run, record how long the person took."""
    log = repo.root / ".sdlc" / "audit.jsonl"
    if not log.is_file():
        return
    for line in reversed(log.read_text(encoding="utf-8").splitlines()[-200:]):
        entry = json.loads(line)
        if entry["call"] == event.get("tool_use_id") and entry.get("verdict") == "ask":
            waited = datetime.now(timezone.utc) - datetime.fromisoformat(entry["at"])
            audit(repo, event, "approved", target=entry["target"], waited_seconds=round(waited.total_seconds(), 1))
            return


def _fingerprint(repo):
    digest = hashlib.sha256(repo.git("rev-parse", "HEAD").encode())
    digest.update(repo.git("diff", "HEAD").encode())
    digest.update((repo.root / "sdlc.json").read_bytes())
    for path in repo.git("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if path and (repo.root / path).is_file():
            digest.update(path.encode() + (repo.root / path).read_bytes())
    return digest.hexdigest()


def stop(event):
    """Verification is part of done: Claude may not finish on a red build or a broken gate."""
    repo = _repo_for(event["cwd"])
    base = repo and repo.merge_base()
    if not base:
        return
    files = repo.changed(base, worktree=True)
    if all(f.endswith(".md") for f in files):
        return
    state_file = repo.root / ".sdlc" / "stop.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    fingerprint = _fingerprint(repo)
    if state.get("verified") == fingerprint:
        return
    failures = gates.check_diff(repo, base, worktree=True)
    # A fix branch holding only its reproducing test is supposed to be red.
    only_test = repo.is_fix and not any(matches(f, repo.config["source_paths"]) for f in files)
    if not failures and not only_test:
        failures = run_all(repo)
    session = event.get("session_id")
    blocks = state.get("blocks", 0) + 1 if state.get("session") == session else 1
    if not failures:
        state = {"verified": _fingerprint(repo)}
    elif blocks > MAX_STOP_BLOCKS:
        state = {}
        emit({"systemMessage": f"NOT VERIFIED after {MAX_STOP_BLOCKS} attempts. A person needs to look:\n"
                               + "\n".join(failures)[:3000]})
    else:
        state = {"session": session, "blocks": blocks}
        emit({"decision": "block", "reason": "This work is not done:\n- " + "\n- ".join(failures)[:6000]
              + "\nFix the cause. Do not weaken a test or a gate. If a person has to act, say exactly what is needed."})
    state_file.parent.mkdir(exist_ok=True)
    state_file.write_text(json.dumps(state), encoding="utf-8")
    audit(repo, event, "stop", verdict="deny" if failures else "allow", reason="; ".join(failures)[:500])


def session_start(event):
    repo = _repo_for(event["cwd"])
    if not repo:
        return
    lines = [f"SDLC state: branch `{repo.branch or 'detached'}`."]
    if not repo.main_ref:
        lines.append(f"There is no `{repo.main}` branch yet, so nothing counts as approved.")
    elif repo.is_fix:
        lines.append("This is a fix branch: the build gate needs a committed failing test instead of a spec and plan.")
    elif repo.change_id:
        stage, step = artifacts.next_step(repo, repo.change_id)
        lines.append(f"Change `{repo.change_id}` is in stage `{stage}`; {step}.")
    else:
        ids = artifacts.changes(repo)
        lines += [f"Changes on {repo.main}: {', '.join(ids[-10:]) or 'none'}. `python -m sdlc status` shows each one's stage."]
    emit({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": " ".join(lines)}})


def main(name):
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    {"pre-tool": pre_tool, "post-tool": post_tool, "stop": stop, "session-start": session_start}[name](event)
