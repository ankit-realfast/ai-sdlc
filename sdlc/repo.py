"""Read-only view of the git repository and the harness config."""
import json
import os
import re
import subprocess
from functools import cached_property, lru_cache
from pathlib import Path

BRANCH_PREFIX = re.compile(r"^(intent|spec|plan|change|fix|release)/")
CHANGE_ID = re.compile(r"[a-z0-9][a-z0-9._-]*")


@lru_cache(maxsize=None)
def _glob_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    # Windows and macOS file systems ignore case, so SRC/a.py is src/a.py.
    return re.compile(out, re.IGNORECASE)


def matches(path, patterns):
    return any(_glob_regex(p).fullmatch(path) for p in patterns)


def frontmatter(text):
    """Flat `key: value` frontmatter. Returns {} when there is none."""
    match = re.match(r"---\r?\n(.*?)\r?\n---\s*(?:\n|$)", text or "", re.S)
    if not match:
        return {}
    pairs = (line.split(":", 1) for line in match[1].splitlines() if ":" in line)
    return {k.strip(): v.split(" #")[0].strip().strip("\"'") for k, v in pairs}


def section(text, heading):
    """Body of a `## heading` section, or None when it is missing."""
    match = re.search(rf"^## {re.escape(heading)}[ \t]*\r?$(.*?)(?=^## |\Z)", text or "", re.M | re.S)
    return match[1].strip() if match else None


class Repo:
    """One gate check or command. Git answers are cached for its lifetime, so make a new one for each check."""

    def __init__(self, cwd="."):
        self._shown = {}
        # Hooks run on every tool call and starting git is slow on Windows, so read what files can answer.
        here = Path(cwd).resolve()
        self.root = next((p for p in (here, *here.parents) if (p / ".git").exists()), None)
        if self.root is None:
            raise RuntimeError(f"not a git repository: {cwd}")

    def run(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def git(self, *args):
        result = self.run(*args)
        if result.returncode:
            raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
        return result.stdout

    @cached_property
    def config(self):
        # SDLC_CONFIG lets managed settings pin a config engineers cannot edit.
        path = os.environ.get("SDLC_CONFIG") or self.root / "sdlc.json"
        return json.loads(Path(path).read_text(encoding="utf-8"))

    @cached_property
    def main(self):
        return self.config["main_branch"]

    @cached_property
    def main_ref(self):
        """The approved line of history: the remote's main, or local main if there is no remote."""
        wanted = [f"refs/remotes/origin/{self.main}", f"refs/heads/{self.main}"]
        found = self.run("for-each-ref", "--format=%(refname)", *wanted).stdout.split()
        return next((ref for ref in wanted if ref in found), None)

    @cached_property
    def branch(self):
        git_dir = self.root / ".git"
        if git_dir.is_file():  # a worktree: .git is a file that names the real directory
            git_dir = self.root / git_dir.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        # Pull request checkouts are detached, so CI supplies the name.
        return head.removeprefix("ref: refs/heads/") if head.startswith("ref:") else os.environ.get("GITHUB_HEAD_REF", "")

    @property
    def is_fix(self):
        return self.branch.removeprefix("worktree-").startswith("fix/")

    @property
    def change_id(self):
        """change/claims-status, worktree-claims-status and claims-status--api all map to claims-status."""
        name = BRANCH_PREFIX.sub("", self.branch.removeprefix("worktree-")).split("--")[0]
        return name if CHANGE_ID.fullmatch(name) and name != self.main else ""

    def show(self, ref, path):
        """File content at a ref, or None."""
        if ref and (ref, path) not in self._shown:
            result = self.run("show", f"{ref}:{path}")
            self._shown[ref, path] = None if result.returncode else result.stdout
        return self._shown.get((ref, path))

    def read(self, path):
        file = self.root / path
        return file.read_text(encoding="utf-8", errors="replace") if file.is_file() else None

    @cached_property
    def has_commits(self):
        return self.run("rev-parse", "--verify", "--quiet", "HEAD").returncode == 0

    def merge_base(self, ref=None):
        ref = ref or self.main_ref
        result = self.run("merge-base", "HEAD", ref) if ref else None
        return result.stdout.strip() if result and result.returncode == 0 else None

    def changed(self, base, worktree=False):
        """{path: status} since base. With worktree, includes uncommitted and untracked files."""
        fields = self.git("diff", "--name-status", "--no-renames", "-z", base,
                          *([] if worktree else ["HEAD"])).split("\0")
        found = dict(zip(fields[1::2], fields[0::2]))
        if worktree:
            others = self.git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
            found.update({p: "A" for p in others if p})
        return found
