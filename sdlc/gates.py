"""Every deterministic gate. Hooks call these as Claude acts; CI calls check_diff on the pull request."""
import re
import shlex
from typing import NamedTuple

from sdlc import artifacts
from sdlc.repo import frontmatter, matches


class Decision(NamedTuple):
    verdict: str  # allow, ask or deny
    reason: str = ""


ALLOW = Decision("allow")

SECRETS = [
    ("AWS access key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("private key", r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"),
    ("GitHub token", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})"),
    ("Anthropic key", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    ("Slack token", r"\bxox[abeprs]-[A-Za-z0-9-]{10,}"),
    ("hard-coded credential",
     r"(?i)(?:password|passwd|secret|api_?key|access_?token)[\"']?\s*[:=]\s*[\"'][^\"'\s${}<>]{12,}[\"']"),
]


def find_secrets(text):
    return [name for name, pattern in SECRETS if re.search(pattern, text or "")]


# ---------------------------------------------------------------- file edits

def _fix_gate(repo, rel):
    """Bug fixes swap the spec and plan for a committed failing test the agent then cannot touch."""
    cfg, base = repo.config, repo.merge_base()
    if matches(rel, cfg["test_paths"]):
        if repo.show("HEAD", rel) is not None:
            return Decision("deny", f"{rel} is committed, so it is locked during a fix. Fix the code, not the "
                                    "test. New cases go in a new test file, committed before the fix.")
        return ALLOW
    added = [p for p, s in repo.changed(base).items() if s == "A" and matches(p, cfg["test_paths"])] if base else []
    if not added:
        return Decision("deny", "Commit a failing test that reproduces the bug before changing code (see /fix-bug).")
    return ALLOW


def _change_gate(repo, rel, base=None):
    """Code needs a merged spec with no open concerns, and a plan (a merged one when risk is high)."""
    change, ref = repo.change_id, base or repo.main_ref
    if not change:
        return Decision("deny", f"Code changes need a branch named change/<id> or fix/<id>, not `{repo.branch or 'detached HEAD'}`.")
    spec = repo.show(ref, artifacts.path(change, "spec"))
    if spec is None:
        return Decision("deny", f"{artifacts.path(change, 'spec')} is not merged to {repo.main}. "
                                f"Run /spec {change} and get its PR approved. For a small bug, use a fix/<id> branch.")
    concerns = artifacts.open_concerns(spec)
    if concerns:
        return Decision("deny", f"The merged spec has unresolved concerns: {'; '.join(concerns)}. "
                                "The product owner resolves these with the policy owners first.")
    plan = artifacts.path(change, "plan")
    if frontmatter(spec).get("risk") == "high":
        if repo.show(ref, plan) is None:
            return Decision("deny", f"This change is high risk, so a tech lead must merge {plan} to {repo.main} first.")
    elif not repo.read(plan):
        return Decision("deny", f"There is no {plan}. Run /plan-change {change} and have the engineer accept it.")
    return ALLOW


def check_edit(repo, rel, base=None):
    """May Claude change this repo-relative path?"""
    cfg = repo.config
    if rel == ".git" or rel.lower().startswith(".git/"):
        return Decision("deny", "Git internals are not edited directly.")
    for rule in cfg["protected_paths"]:
        if matches(rel, rule["paths"]):
            return Decision("deny", f"{rel} is protected: {rule['reason']}")
    if matches(rel, cfg["release_paths"]):
        return Decision("ask", "A release authorization is the release manager's to write.")
    if matches(rel, cfg["harness_paths"]):
        return Decision("ask", f"{rel} is part of the harness that constrains the agent, so a person approves the edit.")
    ticketed = matches(rel, cfg["ticketed_paths"])
    if ticketed:
        spec = repo.show(base or repo.main_ref, artifacts.path(repo.change_id, "spec")) if repo.change_id else None
        if not frontmatter(spec).get("change_ticket"):
            return Decision("deny", f"{rel} needs a change ticket: set `change_ticket` in the spec and get it merged.")
    if ticketed or matches(rel, cfg["source_paths"] + cfg["test_paths"]):
        return _fix_gate(repo, rel) if repo.is_fix else _change_gate(repo, rel, base)
    return ALLOW


# ---------------------------------------------------------------- deployment

def check_deploy(repo, action, env, version=""):
    cfg = repo.config
    if env not in cfg["environments"]:
        return Decision("deny", f"Unknown environment `{env}`. Known: {', '.join(cfg['environments'])}.")
    if action == "status":
        return ALLOW
    gate = cfg["environments"][env]["gate"]
    if action == "rollback":
        if gate != "release" or "rollback-deploy" in cfg["approved_runbooks"]:
            return ALLOW
        return Decision("ask", f"Rollback of {env} is not a pre-approved runbook, so a person confirms it.")
    if gate != "release":
        return Decision(gate, f"Deploying {version} to {env} needs confirmation." if gate != "allow" else "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version):
        return Decision("deny", f"A {env} deploy must name an authorized version.")
    path = f"releases/{version}.md"
    meta = frontmatter(repo.show(repo.main_ref, path))
    missing = [f for f in ("version", "commit", "approved_by") if not meta.get(f)]
    if missing or meta["version"] != version:
        return Decision("deny", f"No release authorization for {version}: the release manager must merge {path} "
                                f"to {repo.main} with version, commit and approved_by filled in (see /release).")
    if repo.run("merge-base", "--is-ancestor", meta["commit"], repo.main_ref).returncode:
        return Decision("deny", f"{path} authorizes commit {meta['commit']}, which is not on {repo.main}.")
    return Decision("ask", f"{version} was authorized by {meta['approved_by']}. Confirm the {env} deploy.")


# ---------------------------------------------------------------- shell commands

WRITERS = {"rm", "mv", "cp", "tee", "touch", "truncate", "install", "ln", "dd", "del", "erase", "move", "copy",
           "remove-item", "set-content", "add-content", "out-file", "new-item", "move-item", "copy-item",
           "clear-content", "rename-item", "ri", "sc", "ac", "ni", "mi", "ci", "rni", "unlink", "patch"}
IN_PLACE = {"sed", "perl", "ruby"}
INERT = {"git", "echo", "printf", "grep", "rg", "cat", "head", "tail", "ls", "write-output", "select-string"}
WRAPPERS = {"sudo", "env", "command", "exec", "time", "nohup", "&"}


def _segments(command):
    """Split a command line into argument lists, one per simple command."""
    text = command.replace("\\\n", " ").replace("\\", "/")
    lexer = shlex.shlex(text.replace("\n", " ; "), posix=True, punctuation_chars="();<>|&")
    lexer.whitespace_split, lexer.commenters = True, ""
    try:
        tokens = list(lexer)
    except ValueError:  # unbalanced quotes, e.g. a heredoc with an apostrophe
        tokens = re.findall(r"[;|&<>]+|[^\s;|&<>\"']+", text.replace("\n", " ; "))
    segment = []
    for token in tokens:
        if token and set(token) <= set("();|&") and token != "&>":
            if segment:
                yield segment
            segment = []
        else:
            segment.append(token)
    if segment:
        yield segment


def _git_command(repo, args):
    """Subcommands that would let the agent approve, forge or bypass."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-c" and i + 1 < len(args) and args[i + 1].lower().startswith("core.hookspath"):
            return Decision("deny", "Git hooks may not be bypassed.")
        i += 2 if args[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    if i >= len(args):
        return ALLOW
    sub, rest = args[i], args[i + 1:]
    main, plain = repo.main, [a for a in rest if not a.startswith("-")]
    if "--no-verify" in rest or (sub == "commit" and "-n" in rest):
        return Decision("deny", "Git hooks may not be bypassed.")
    if sub == "push":
        targets = [a.lstrip("+").split(":")[-1].removeprefix("refs/heads/") for a in plain[1:]]
        implicit = repo.branch == main and (not targets or "HEAD" in targets)
        if main in targets or implicit or {"--all", "--mirror"} & set(rest):
            return Decision("deny", f"Nothing is pushed to {main} directly. Push a branch and open a PR.")
        if {"-f", "--force"} & set(rest) or any(a.startswith("+") for a in plain):
            return Decision("deny", "Force pushes rewrite the audit trail. Use a new commit.")
    if sub in ("commit", "merge", "cherry-pick", "rebase", "am", "pull") and repo.branch == main and repo.has_commits:
        if sub != "pull" or "--ff-only" not in rest:
            return Decision("deny", f"{main} records approvals, so the agent does not commit to it. "
                                    "Work on a branch (to update: git pull --ff-only).")
    if sub in ("update-ref", "symbolic-ref", "replace") or (sub == "fetch" and any(":" in a and "://" not in a and "@" not in a for a in plain)):
        return Decision("deny", "Refs are the approval record and may not be rewritten.")
    if sub == "branch" and main in plain and re.search(r"(^| )(-[a-zA-Z]*[fDMC]|--force|--delete)", " ".join(rest)):
        return Decision("deny", f"{main} may not be moved or deleted.")
    if sub in ("checkout", "switch") and main in plain and {"-B", "-C"} & set(rest):
        return Decision("deny", f"{main} may not be moved.")
    if sub == "remote" and plain[:1] and plain[0] in ("add", "set-url", "remove", "rename"):
        return Decision("ask", "Changing remotes changes where approvals are read from.")
    if sub in ("rm", "mv", "restore", "checkout"):
        return _worst(check_edit(repo, a) for a in plain if (repo.root / a).is_file() and sub in ("rm", "mv"))
    return ALLOW


def _gh_command(args):
    line = " ".join(args)
    if re.match(r"pr merge\b", line):
        return Decision("deny", "The agent does not merge. A code owner approves and merges.")
    if re.match(r"pr review\b", line) and re.search(r"(^| )(--approve|-a)\b", line):
        return Decision("deny", "The agent that writes code cannot approve it.")
    if args[:1] == ["api"] and re.search(r"/(merge|reviews|merges|protection|rulesets|deployments|environments|git/refs)\b", line) \
            and re.search(r"(-X|--method)[ =]?(?!GET)|(^| )(-f|-F|--field|--raw-field|--input)\b", line):
        return Decision("deny", "Approvals, merges, refs and branch protection are changed by people, not the agent.")
    if re.match(r"workflow run\b", line) and "deploy" in line:
        return Decision("deny", "Deploy through the `deploy` MCP tools, which apply the release gate.")
    return ALLOW


def _worst(decisions):
    rank = {"allow": 0, "ask": 1, "deny": 2}
    return max(decisions, key=lambda d: rank[d.verdict], default=ALLOW)


def _segment(repo, argv, rel):
    redirects = [argv[i + 1] for i, t in enumerate(argv[:-1]) if re.fullmatch(r"&?>[>|&]*", t)]
    found = [check_edit(repo, r) for r in map(rel, redirects) if r]
    while argv and (argv[0].lower() in WRAPPERS or re.fullmatch(r"\w+=.*", argv[0])):
        argv = argv[1:]
    if not argv:
        return _worst(found)
    name = re.sub(r"\.(exe|cmd|bat|ps1)$", "", argv[0].rsplit("/", 1)[-1].lower())
    args, line = argv[1:], " ".join(argv)
    if name == "git":
        found.append(_git_command(repo, args))
    elif name == "gh":
        found.append(_gh_command(args))
    elif name in ("bash", "sh", "zsh", "pwsh", "powershell", "cmd", "eval", "xargs"):
        inner = " ".join(a for a in args if not re.fullmatch(r"[-/]\w+", a))
        found.append(check_shell(repo, inner, rel))
    elif name in WRITERS or (name in IN_PLACE and any(re.match(r"-\w*i|--in-place", a) for a in args)):
        found += [check_edit(repo, r) for r in map(rel, (a for a in args if not a.startswith("-"))) if r]
    if name not in INERT and name != "gh":
        ours = re.search(r"\bsdlc (deploy|rollback) (\S+)(?: (\S+))?", line)
        if ours:
            found.append(check_deploy(repo, ours[1], ours[2], ours[3] or ""))
        elif re.search(r"deploy|rollout|release", line, re.I) and re.search(r"\bprod(uction)?\b", line, re.I):
            found.append(Decision("deny", "Production is reached only through the `deploy` MCP tools, "
                                          "which require a release authorization (see /release)."))
    return _worst(found)


def check_shell(repo, command, rel):
    """Best effort: a shell can always hide a write, so check_diff repeats the file gates on the result.

    rel maps a path argument to a repo-relative path, or None when it is outside the repository."""
    return _worst(_segment(repo, s, rel) for s in _segments(command))


# ---------------------------------------------------------------- the finished diff

def check_diff(repo, base, worktree=False):
    """Every gate again, on what actually changed. Returns violations.

    With worktree (the Stop hook), drafts are still being written, so artifact completeness is left to CI."""
    cfg, found = repo.config, []
    files = repo.changed(base, worktree)
    code = [p for p in files if matches(p, cfg["source_paths"] + cfg["test_paths"] + cfg["ticketed_paths"])]
    # Approvals are read from main as it is now; the diff starts where the branch left it.
    approved = repo.main_ref or base

    for path in files:
        if not worktree and path.count("/") == 2 and path.startswith("intent/") and files[path] != "D":
            kind = path.rsplit("/", 1)[1].removesuffix(".md")
            if kind in artifacts.SECTIONS:
                source = cfg["source_of_truth"][kind]
                found += [f"{path}: {p}" for p in artifacts.problems(kind, repo.read(path) or "", source)]
            if kind == "spec":
                found += [f"{path}: unresolved concern: {c}" for c in artifacts.open_concerns(repo.read(path) or "")]
        for rule in cfg["protected_paths"]:
            if matches(path, rule["paths"]):
                found.append(f"{path} is protected: {rule['reason']}")

    if code and repo.is_fix:
        found += _check_fix(repo, base, files, code, worktree)
    elif code:
        found += sorted({d.reason for d in (check_edit(repo, p, approved) for p in code) if d.verdict == "deny"})
        plan = repo.read(artifacts.path(repo.change_id, "plan")) if repo.change_id else None
        if plan:
            found += [f"{p} changed but {artifacts.path(repo.change_id, 'plan')} does not list it: update the plan "
                      "in the same commit" for p in artifacts.unplanned(plan, code)]

    added = repo.git("diff", "--unified=0", "--no-renames", base, *([] if worktree else ["HEAD"]))
    current = ""
    for line in added.splitlines():
        if line.startswith("+++ "):
            current = line[6:]
        elif line.startswith("+"):
            found += [f"{current}: contains a {name}" for name in find_secrets(line)]
    return list(dict.fromkeys(found))


def _check_fix(repo, base, files, code, worktree):
    cfg, found = repo.config, []
    tests = [p for p in code if matches(p, cfg["test_paths"])]
    source = [p for p in code if p not in tests]
    if len(source) > cfg["fix_max_files"]:
        found.append(f"{len(source)} source files is too large for a fix/ branch (limit {cfg['fix_max_files']}): "
                     "write it up with /intent")
    if any(matches(p, cfg["ticketed_paths"]) for p in code):
        found.append("migrations and infrastructure need a spec with a change ticket, not a fix/ branch")
    found += [f"{p}: an existing test was changed or deleted during a fix" for p in tests if files[p] != "A"]
    if source and not any(files[p] == "A" for p in tests):
        found.append("a fix needs a new test that reproduces the bug")
    log = repo.git("log", "--reverse", "--format=%x00%H", "--name-only", f"{base}..HEAD").split("\0")[1:]
    commits = [set(c.split("\n")[1:]) - {""} for c in log]
    for path in tests:
        touched = [i for i, c in enumerate(commits) if path in c]
        dirty = worktree and touched and path in repo.git("diff", "--name-only", "HEAD").splitlines()
        if files[path] == "A" and (len(touched) > 1 or dirty):
            found.append(f"{path}: the reproducing test was changed after it was committed")
    first_test = next((i for i, c in enumerate(commits) if c & set(tests)), None)
    first_code = next((i for i, c in enumerate(commits) if c & set(source)), None)
    if first_code is not None and first_test is not None and first_code <= first_test:
        found.append("commit the failing test on its own, before the fix")
    return found
