"""What still has to be set up before the harness can be trusted."""
import json
import re
import shutil
import subprocess

from sdlc import artifacts
from sdlc.repo import frontmatter


def report(repo):
    cfg, todo = repo.config, []

    def need(ok, message):
        if not ok:
            todo.append(message)

    def text(path):
        return repo.read(path) or ""

    need(repo.main_ref, f"commit to `{cfg['main_branch']}`: nothing counts as approved until it exists")
    need(repo.run("remote", "get-url", "origin").returncode == 0,
         "add an `origin` remote: without one, approvals are read from local main, which has no branch protection")
    need(shutil.which("claude"), "install Claude Code")
    if shutil.which("claude"):
        out = subprocess.run([shutil.which("claude"), "--version"], capture_output=True, text=True).stdout
        found = re.match(r"(\d+)\.(\d+)\.(\d+)", out)
        need(found and tuple(map(int, found.groups())) >= (2, 1, 295),
             "upgrade Claude Code to 2.1.295 or later: older versions ignore onFailure, so a crashed gate lets the call through")
    settings = json.loads(text(".claude/settings.json") or "{}").get("hooks", {})
    need({"PreToolUse", "PostToolUse", "Stop", "SessionStart"} <= set(settings), ".claude/settings.json does not register every hook")
    need("@your-org/" not in text(".github/CODEOWNERS"), "replace the @your-org teams in .github/CODEOWNERS")
    need(cfg["commands"]["test"] and "sdlc.tests" not in cfg["commands"]["test"],
         "point commands.build/lint/test in sdlc.json at your product (test still runs the harness's own suite)")
    need("<<" not in text("CLAUDE.md"), "fill the <<placeholders>> in CLAUDE.md")
    for policy in sorted((repo.root / ".claude" / "skills").glob("policy-*/SKILL.md")):
        need("NOT RECORDED" not in policy.read_text(encoding="utf-8"),
             f"record the policy and its owner in .claude/skills/{policy.parent.name}/SKILL.md")
    cases = len(list((repo.root / "evals" / "cases").glob("*.json")))
    need(cases >= 20, f"add eval cases from real work: {cases} exist, the playbook asks for 20 to 50")
    for env, item in cfg["environments"].items():
        need(item.get("deploy") and item.get("rollback"), f"set deploy, status and rollback commands for {env} in sdlc.json")
    for change in artifacts.changes(repo):
        if (repo.show(repo.main_ref, artifacts.path(change, "spec")) and
                not frontmatter(repo.show(repo.main_ref, artifacts.path(change, "spec"))).get("risk")):
            todo.append(f"intent/{change}/spec.md has no risk level")
    return todo
