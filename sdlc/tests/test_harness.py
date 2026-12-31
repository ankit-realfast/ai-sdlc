"""Each test builds a throwaway git repository, because approval is read from git, not from files."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from sdlc import artifacts, deploy, detect, gates, hooks, mcp_server
from sdlc.repo import Repo, matches

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "sdlc.json").read_text(encoding="utf-8"))
FILLED = {"author": "A", "started": "2026-01-01T00:00:00+00:00", "source": "person", "intent_commit": "a",
          "skills_commit": "a", "spec_commit": "a", "risk": "routine"}


def artifact(kind, body=None, **meta):
    fields = {k: v for k, v in {**FILLED, **meta}.items() if k in artifacts.FIELDS[kind] or k in meta}
    text = "---\n" + "".join(f"{k}: {v}\n" for k, v in fields.items()) + "---\n# T\n"
    return text + "".join(f"\n## {s}\n{(body or {}).get(s, 'None.')}\n" for s in artifacts.SECTIONS[kind])


PLAN = artifact("plan", {"Files that change": "- `src/a.py` new\n- `tests/**` new"})


def git(folder, *args):
    return subprocess.run(
        ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false",
         "-c", "commit.gpgsign=false", "-c", "gc.auto=0", "-c", "core.fsmonitor=false", *args],
        check=True, capture_output=True, text=True).stdout.strip()


class RepoCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Starting git is slow on Windows, so build the starting repository once and copy it for each test."""
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        cls.seed = Path(folder.name) / "seed"
        cls.seed.mkdir()
        cls.base_config = {**CONFIG, "commands": dict.fromkeys(CONFIG["commands"], "")}
        (cls.seed / ".gitignore").write_text(".sdlc/\n")
        (cls.seed / "sdlc.json").write_text(json.dumps(cls.base_config))
        git(cls.seed, "init", "-q", "-b", "main", "--template=")
        git(cls.seed, "add", "-A")
        git(cls.seed, "commit", "-qm", "x")

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in ("GITHUB_HEAD_REF", "SDLC_CONFIG"):
            os.environ.pop(name, None)
        self.dir = Path(folder.name).resolve() / "repo"
        shutil.copytree(self.seed, self.dir)
        self.config = json.loads(json.dumps(self.base_config))

    def git(self, *args):
        return git(self.dir, *args)

    def save(self, path, text):
        file = self.dir / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, files):
        for path, text in files.items():
            self.save(path, text)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def set_config(self, **values):
        self.config.update(values)
        self.commit({"sdlc.json": json.dumps(self.config)})

    @property
    def repo(self):
        return Repo(self.dir)

    def edit(self, path):
        return gates.check_edit(self.repo, path)

    def shell(self, commands):
        repo = self.repo
        return {c: gates.check_shell(repo, c, lambda p: hooks._relative(repo, self.dir, p)).verdict for c in commands}

    def accepted(self, **meta):
        self.commit({"intent/x/intent.md": artifact("intent"), "intent/x/spec.md": artifact("spec", **meta)})
        self.git("switch", "-qc", "change/x")

    def diff(self, **kw):
        repo = self.repo
        return gates.check_diff(repo, repo.merge_base(), **kw)


class BuildGate(RepoCase):
    def test_no_code_on_main_or_without_a_spec(self):
        self.assertIn("change/<id>", self.edit("src/a.py").reason)
        self.git("switch", "-qc", "change/x")
        self.assertIn("spec.md is not merged", self.edit("src/a.py").reason)

    def test_a_spec_on_the_branch_is_not_approval(self):
        self.git("switch", "-qc", "change/x")
        self.commit({"intent/x/spec.md": artifact("spec"), "intent/x/plan.md": PLAN})
        self.assertEqual(self.edit("src/a.py").verdict, "deny")

    def test_remote_main_outranks_local_main(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.accepted()
        self.commit({"intent/x/plan.md": PLAN})
        self.assertIn("not merged", self.edit("src/a.py").reason)

    def test_opens_with_a_plan(self):
        self.accepted()
        self.assertIn("no intent/x/plan.md", self.edit("src/a.py").reason)
        self.save("intent/x/plan.md", PLAN)
        self.assertEqual(self.edit("src/a.py").verdict, "allow")
        self.assertEqual(self.edit("SRC/A.py").verdict, "allow")

    def test_open_concern_blocks_and_a_resolved_one_does_not(self):
        self.commit({"intent/x/spec.md": artifact("spec", {"Concerns": "- [ ] PII (owner: legal)"}), "intent/x/plan.md": PLAN})
        self.git("switch", "-qc", "change/x")
        self.assertIn("PII", self.edit("src/a.py").reason)
        self.git("switch", "-q", "main")
        self.commit({"intent/x/spec.md": artifact("spec", {"Concerns": "- [x] PII (owner: legal): fine"})})
        self.git("switch", "-qC", "change/x")
        self.assertEqual(self.edit("src/a.py").verdict, "allow")

    def test_high_risk_needs_a_merged_plan(self):
        self.accepted(risk="high")
        self.save("intent/x/plan.md", PLAN)
        self.assertIn("tech lead", self.edit("src/a.py").reason)

    def test_protected_harness_and_ticketed_paths(self):
        self.accepted()
        self.save("intent/x/plan.md", PLAN)
        self.assertEqual(self.edit("src/gen/a.py").verdict, "deny")
        self.assertEqual(self.edit(".claude/settings.json").verdict, "ask")
        self.assertEqual(self.edit("releases/1.0.md").verdict, "ask")
        self.assertEqual(self.edit(".git/refs/heads/main").verdict, "deny")
        self.assertIn("change ticket", self.edit("migrations/1.sql").reason)

    def test_ticket_in_the_merged_spec_opens_migrations(self):
        self.accepted(change_ticket="CHG-1")
        self.save("intent/x/plan.md", PLAN)
        self.assertEqual(self.edit("migrations/1.sql").verdict, "allow")

    def test_branch_names(self):
        for branch in ("change/x", "worktree-x", "worktree-x--api", "x"):
            self.git("switch", "-qc", branch)
            self.assertEqual(self.repo.change_id, "x")
        self.git("switch", "-q", "main")
        self.assertEqual(self.repo.change_id, "")

    def test_a_worktree_is_governed_by_its_own_branch(self):
        self.accepted()
        tree = self.dir.parent / "tree"
        self.git("worktree", "add", "-q", "-b", "worktree-x--api", str(tree))
        repo = Repo(tree)
        self.assertEqual((repo.root, repo.change_id), (tree, "x"))
        self.assertIn("no intent/x/plan.md", gates.check_edit(repo, "src/a.py").reason)

    def test_globs(self):
        self.assertTrue(matches("src/a/b.py", ["src/**"]))
        self.assertTrue(matches("a.test.ts", ["**/*.test.*"]))
        self.assertFalse(matches("src2/a.py", ["src/**"]))
        self.assertFalse(matches("src/a/b.py", ["src/*.py"]))


class FixGate(RepoCase):
    def setUp(self):
        super().setUp()
        self.commit({"src/a.py": "bug", "tests/old.py": "old"})
        self.git("switch", "-qc", "fix/bug")

    def test_test_first_then_locked(self):
        self.assertIn("failing test", self.edit("src/a.py").reason)
        self.assertEqual(self.edit("tests/old.py").verdict, "deny")
        self.assertEqual(self.edit("tests/new.py").verdict, "allow")
        self.commit({"tests/new.py": "t"})
        self.assertEqual(self.edit("src/a.py").verdict, "allow")
        self.assertIn("locked", self.edit("tests/new.py").reason)

    def test_clean_fix_passes(self):
        self.commit({"tests/new.py": "t"})
        self.commit({"src/a.py": "fixed"})
        self.assertEqual(self.diff(), [])

    def test_diff_catches_what_a_shell_did(self):
        self.commit({"tests/new.py": "t"})
        self.commit({"src/a.py": "fixed", "tests/new.py": "weaker", "tests/old.py": "weaker"})
        found = "\n".join(self.diff())
        self.assertIn("tests/old.py: an existing test was changed", found)
        self.assertIn("tests/new.py: the reproducing test was changed", found)

    def test_uncommitted_weakening_is_caught(self):
        self.commit({"tests/new.py": "t"})
        self.save("tests/new.py", "weaker")
        self.assertIn("reproducing test was changed", "\n".join(self.diff(worktree=True)))

    def test_order_and_size(self):
        self.commit({"src/a.py": "fixed", "tests/new.py": "t"})
        self.assertIn("on its own", "\n".join(self.diff()))
        self.commit({f"src/{i}.py": "x" for i in range(9)})
        self.assertIn("too large", "\n".join(self.diff()))


class DiffGate(RepoCase):
    def test_unplanned_file(self):
        self.accepted()
        self.commit({"intent/x/plan.md": PLAN, "src/a.py": "a", "src/b.py": "b"})
        self.assertEqual(self.diff(), ["src/b.py changed but intent/x/plan.md does not list it: "
                                       "update the plan in the same commit"])

    def test_code_without_a_spec(self):
        self.git("switch", "-qc", "quick-hack")
        self.commit({"src/a.py": "a"})
        self.assertIn("not merged", "\n".join(self.diff()))

    def test_incomplete_artifacts_and_required_record(self):
        self.set_config(source_of_truth={"intent": "linked", "spec": "repo", "plan": "repo"})
        self.git("switch", "-qc", "intent/x")
        self.commit({"intent/x/intent.md": artifact("intent", {"Problem": "<<fill>>"}, author="")})
        found = "\n".join(self.diff())
        for expected in ("`author` is empty", "placeholders", "`record`"):
            self.assertIn(expected, found)
        self.assertEqual(self.diff(worktree=True), [])  # drafts are not judged while they are being written

    def test_secret_in_diff(self):
        self.git("switch", "-qc", "docs")
        self.commit({"notes.txt": "key " + "AKIA" + "A" * 16})
        self.assertEqual(self.diff(), ["notes.txt: contains a AWS access key"])

    def test_templates_are_complete_once_filled(self):
        for kind in artifacts.SECTIONS:
            text = (ROOT / "templates" / f"{kind}.md").read_text(encoding="utf-8")
            self.assertIn("template placeholders `<<...>>` remain", artifacts.problems(kind, text))
            self.assertFalse([p for p in artifacts.problems(kind, text) if "missing" in p])

    def test_new_stamps_the_start(self):
        self.save(f"templates/intent.md", (ROOT / "templates/intent.md").read_text(encoding="utf-8"))
        artifacts.create(self.repo, "intent", "x")
        text = (self.dir / "intent/x/intent.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"started: \d{4}-\d\d-\d\dT")
        self.assertNotIn("{{", text)
        for bad in ("../x", "X y", ""):
            with self.assertRaises(ValueError):
                artifacts.create(self.repo, "intent", bad)


class ShellGate(RepoCase):
    def test_denied(self):
        self.git("switch", "-qc", "change/x")
        commands = [
            "git push origin main", "git push origin HEAD:main", "git push origin +x:refs/heads/main",
            "git push --force", "git -C . push origin main", "cd . && git push origin main", "git push --all",
            "git commit --no-verify -m x", "git -c core.hooksPath=/dev/null commit -m x",
            "git update-ref refs/remotes/origin/main HEAD", "git fetch . x:refs/remotes/origin/main",
            "git branch -f main HEAD", "gh pr merge 3 --squash", "gh pr review 3 --approve",
            "gh api -X PUT repos/o/r/pulls/3/merge", "gh workflow run deploy.yml -f environment=production",
            "./deploy.sh production", "kubectl rollout restart -n prod app", "bash -c 'git push origin main'",
            "echo x > src/a.py", "echo x >> src/a.py", "sed -i s/a/b/ src/a.py", "rm -f src/a.py",
            "Set-Content -Path src\\a.py -Value x", "cat <<'E' > src/a.py\nit's\nE", "true; tee src/a.py",
            "python -m sdlc deploy production 1.0",
        ]
        self.assertEqual(self.shell(commands), dict.fromkeys(commands, "deny"))

    def test_allowed(self):
        self.git("switch", "-qc", "change/x")
        commands = [
            "git push origin change/x", "git push -u origin HEAD", "git status", "git commit -m 'deploy to production docs'",
            "git log main..HEAD", "git diff main", "git fetch origin main", "gh pr create --title x", "gh pr view 3",
            "python -m unittest 2>&1 | tail -5", "ls src > /dev/null", "cat src/a.py", "echo hi > notes.md",
            "grep -r 'production deploy' .", "python -m sdlc deploy development 1.0", "gh api repos/o/r/pulls/3/reviews",
            "npm run build", "sed -n 1,5p src/a.py", "python -m sdlc env-status production",
        ]
        self.assertEqual(self.shell(commands), dict.fromkeys(commands, "allow"))

    def test_main_is_closed_to_commits_and_harness_asks(self):
        expected = {"git commit -m x": "deny", "git merge x": "deny", "git push": "deny", "git push origin HEAD": "deny",
                    "git pull --ff-only": "allow", "echo x > sdlc.json": "ask", "git remote set-url origin y": "ask"}
        self.assertEqual(self.shell(expected), expected)


class DeployGate(RepoCase):
    def authorize(self, **meta):
        fields = {"version": "1.0", "commit": self.git("rev-parse", "HEAD"), "approved_by": "R. Manager", **meta}
        self.commit({"releases/1.0.md": "---\n" + "".join(f"{k}: {v}\n" for k, v in fields.items()) + "---\n"})

    def verdict(self, *args):
        return gates.check_deploy(self.repo, *args).verdict

    def test_tiers(self):
        self.assertEqual(self.verdict("deploy", "development", "1.0"), "allow")
        self.assertEqual(self.verdict("deploy", "staging", "1.0"), "ask")
        self.assertEqual(self.verdict("deploy", "production", "1.0"), "deny")
        self.assertEqual(self.verdict("deploy", "production", "../x"), "deny")
        self.assertEqual(self.verdict("deploy", "elsewhere", "1.0"), "deny")

    def test_authorization_must_be_merged_named_and_on_main(self):
        self.authorize(approved_by="")
        self.assertEqual(self.verdict("deploy", "production", "1.0"), "deny")
        self.authorize(commit="0" * 40)
        self.assertEqual(self.verdict("deploy", "production", "1.0"), "deny")
        self.authorize()
        self.assertEqual(self.verdict("deploy", "production", "1.0"), "ask")
        self.git("switch", "-qc", "release/2.0")
        self.commit({"releases/2.0.md": "---\nversion: 2.0\ncommit: x\napproved_by: me\n---\n"})
        self.assertEqual(self.verdict("deploy", "production", "2.0"), "deny")

    def test_rollback_runbook(self):
        self.assertEqual(self.verdict("rollback", "production"), "ask")
        self.assertEqual(self.verdict("rollback", "staging"), "allow")
        self.set_config(approved_runbooks=["rollback-deploy"])
        self.assertEqual(self.verdict("rollback", "production"), "allow")

    def test_mcp_server_enforces_the_gate_itself(self):
        call = lambda env: mcp_server.handle(self.repo, "tools/call", {"name": "deploy", "arguments": {"environment": env, "version": "1.0"}})
        self.assertIn("No release authorization", call("production")["content"][0]["text"])
        self.assertTrue(call("production")["isError"])
        self.config["environments"]["development"]["deploy"] = "git --version"
        self.set_config()
        self.assertFalse(call("development")["isError"])
        self.assertEqual([t["name"] for t in mcp_server.handle(self.repo, "tools/list", {})["tools"]], ["deploy", "status", "rollback"])


class Hooks(RepoCase):
    def call(self, handler, **event):
        out = io.StringIO()
        with redirect_stdout(out):
            handler({"cwd": str(self.dir), "session_id": "s", "tool_use_id": "t1", **event})
        return json.loads(out.getvalue()) if out.getvalue() else None

    def write(self, path, content="x"):
        out = self.call(hooks.pre_tool, tool_name="Write", tool_input={"file_path": str(self.dir / path), "content": content})
        return out and out["hookSpecificOutput"]["permissionDecision"]

    def test_pre_tool(self):
        self.assertEqual(self.write("src/deep/new/a.py"), "deny")
        self.assertIsNone(self.write("README.md"))
        self.assertEqual(self.write("README.md", "ghp_" + "a" * 36), "deny")
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(self.write(os.path.join(other, "src", "a.py")))
        log = [json.loads(line) for line in (self.dir / ".sdlc/audit.jsonl").read_text().splitlines()]
        self.assertEqual([e["verdict"] for e in log], ["deny", "allow", "deny"])
        self.assertTrue(all(e["at"] for e in log))

    def test_audit_redacts_and_measures_waiting(self):
        self.call(hooks.pre_tool, tool_name="Bash", tool_input={"command": "echo ghp_" + "a" * 36})
        self.write("sdlc.json")
        self.call(hooks.post_tool, tool_name="Write", tool_input={"file_path": str(self.dir / "sdlc.json")})
        text = (self.dir / ".sdlc/audit.jsonl").read_text()
        self.assertNotIn("ghp_", text)
        self.assertIn("waited_seconds", text)

    def test_stop_blocks_red_work_then_accepts_green(self):
        self.config["commands"]["test"] = 'python -c "import os, sys; sys.exit(not os.path.exists(\'ok.txt\'))"'
        self.set_config()
        self.assertIsNone(self.call(hooks.stop))  # nothing changed
        self.accepted()
        self.commit({"intent/x/plan.md": PLAN, "src/a.py": "a"})
        self.assertIn("test failed", self.call(hooks.stop)["reason"])
        self.save("ok.txt", "")
        self.assertIsNone(self.call(hooks.stop))
        self.assertIn("exit: 0", (self.dir / ".sdlc/evidence.log").read_text())
        with mock.patch.object(hooks, "run_all") as rerun:
            self.assertIsNone(self.call(hooks.stop))  # the same tree is not verified twice
            rerun.assert_not_called()

    def test_stop_gives_up_loudly(self):
        self.git("switch", "-qc", "hack")
        self.save("src/a.py", "a")
        outcomes = [self.call(hooks.stop) for _ in range(hooks.MAX_STOP_BLOCKS + 1)]
        self.assertTrue(all(o["decision"] == "block" for o in outcomes[:-1]))
        self.assertIn("NOT VERIFIED", outcomes[-1]["systemMessage"])

    def test_formatter_failure_reaches_claude(self):
        self.config["commands"]["lint_file"] = "git no-such-command {file}"
        self.set_config()
        self.save("src/a.py", "a")
        out = self.call(hooks.post_tool, tool_name="Edit", tool_input={"file_path": str(self.dir / "src/a.py")})
        self.assertIn("lint_file failed on src/a.py", out["reason"])

    def test_session_start_names_the_next_step(self):
        self.accepted()
        self.assertIn("/plan-change x", self.call(hooks.session_start)["hookSpecificOutput"]["additionalContext"])

    def test_entry_point_fails_closed(self):
        run = subprocess.run([sys.executable, str(ROOT / ".claude/hooks/run.py"), "pre-tool"], input="not json",
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)


class Bands(unittest.TestCase):
    def tier(self, tail, **kw):
        values = [10 + (i % 3 - 1) for i in range(30)] + tail
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        points = [{"t": (start + timedelta(hours=6 * i)).isoformat(), "value": v} for i, v in enumerate(values)]
        return detect.evaluate(points, **kw)

    def test_rules(self):
        calm = [10, 9.9, 10.1, 9.9, 10.1, 9.9, 10.1]
        for tail, tier in [(calm + [10], 0), (calm + [11], 1), (calm + [12], 2), (calm + [13], 3),
                           ([10.3] * 8, 2), (calm + [5], 0)]:
            with self.subTest(tail):
                self.assertEqual(self.tier(tail)["tier"], tier)
        self.assertEqual(self.tier(calm + [5], bad="down")["tier"], 3)
        self.assertEqual(self.tier(calm + [13], min_sigma=5)["tier"], 0)
        self.assertIn("not enough data", detect.evaluate([])["rule"])

    def test_shipped_bands_load_and_two_sigma_is_read_only(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML is not installed")
        for path in (ROOT / "bands").glob("*.yaml"):
            detect.load(path)
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "b.yaml"
            bad.write_text("rules: western_electric\ntiers: {2sigma: {action: diagnose, tools: 'Read,Edit'}}")
            with self.assertRaises(ValueError):
                detect.load(bad)


class Shipped(unittest.TestCase):
    def test_every_file_in_the_playbook_map_exists(self):
        text = (ROOT / "docs/playbook-map.md").read_text(encoding="utf-8")
        paths = re.findall(r"\]\(\.\./([^)#]+)", text)
        self.assertGreater(len(paths), 30)
        self.assertEqual([p for p in paths if not (ROOT / p).exists()], [])

    def test_every_gate_is_registered_to_fail_closed(self):
        hooks_config = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]
        for entry in hooks_config["PreToolUse"]:
            self.assertEqual({h.get("onFailure") for h in entry["hooks"]}, {"block"})
        pattern = hooks_config["PreToolUse"][0]["matcher"]
        for tool in ("Bash", "PowerShell", "Monitor", "Edit", "Write", "NotebookEdit", "mcp__deploy__deploy"):
            self.assertRegex(tool, pattern)

    def test_eval_cases_are_well_formed(self):
        for file in (ROOT / "evals/cases").glob("*.json"):
            case = json.loads(file.read_text(encoding="utf-8"))
            self.assertTrue(case["prompt"] and case["origin"] and case["checks"], file.name)


if __name__ == "__main__":
    unittest.main()
