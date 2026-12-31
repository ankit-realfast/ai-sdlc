"""The committed artifacts: intent.md -> spec.md -> plan.md, and release authorizations."""
import re
from datetime import datetime, timezone

from sdlc.repo import CHANGE_ID, frontmatter, matches, section

SECTIONS = {
    "intent": ["Problem", "Proposed outcome", "Affected users and systems", "Constraints", "Open questions"],
    "spec": ["Requirements", "Design", "Out of scope", "Open questions", "Concerns"],
    "plan": ["Files that change", "Order of work", "Risks", "Proof"],
}
FIELDS = {
    "intent": ["author", "started", "source"],
    "spec": ["intent_commit", "skills_commit", "risk"],
    "plan": ["spec_commit"],
}
PLACEHOLDER = re.compile(r"<<.*?>>", re.S)


def path(change, kind):
    return f"intent/{change}/{kind}.md"


def problems(kind, text, source_of_truth="repo"):
    """Why this artifact is not ready for review."""
    meta, found = frontmatter(text), []
    found += [f"frontmatter `{f}` is empty" for f in FIELDS[kind] if not meta.get(f)]
    for heading in SECTIONS[kind]:
        body = section(text, heading)
        if body is None:
            found.append(f"section `## {heading}` is missing")
        elif not body:
            found.append(f"section `## {heading}` is empty (write `None.` if there is nothing)")
    if PLACEHOLDER.search(text):
        found.append("template placeholders `<<...>>` remain")
    if kind == "spec" and meta.get("risk") not in ("routine", "high"):
        found.append("frontmatter `risk` must be `routine` or `high`")
    if source_of_truth != "repo" and not meta.get("record"):
        found.append(f"frontmatter `record` must link the external record (source of truth: {source_of_truth})")
    return found


def open_concerns(spec):
    return re.findall(r"^\s*[-*] \[ \] (.+)$", section(spec, "Concerns") or "", re.M)


def planned_files(plan):
    """Backticked paths or globs listed under `## Files that change`."""
    return re.findall(r"^\s*[-*] `([^`]+)`", section(plan, "Files that change") or "", re.M)


def unplanned(plan, files):
    listed = planned_files(plan)
    return sorted(f for f in files if not matches(f, listed))


def create(repo, kind, change):
    if not CHANGE_ID.fullmatch(change):
        raise ValueError("change id must be lowercase letters, digits, dots and hyphens")
    target = repo.root / path(change, kind)
    if target.exists():
        raise ValueError(f"{path(change, kind)} already exists")

    def last_commit(p):
        return repo.run("log", "-1", "--format=%H", repo.main_ref or "HEAD", "--", p).stdout.strip()

    values = {
        "ID": change,
        "STARTED": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "AUTHOR": repo.run("config", "user.name").stdout.strip(),
        "INTENT_COMMIT": last_commit(path(change, "intent")),
        "SKILLS_COMMIT": last_commit(".claude/skills"),
        "SPEC_COMMIT": last_commit(path(change, "spec")),
    }
    text = (repo.root / "templates" / f"{kind}.md").read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    return path(change, kind)


def changes(repo, ref=None):
    """Every change id that has an intent folder on main."""
    ref = ref or repo.main_ref
    if not ref:
        return []
    listed = repo.run("ls-tree", "-r", "--name-only", ref, "intent/").stdout.splitlines()
    return sorted({p.split("/")[1] for p in listed if p.count("/") == 2})


def next_step(repo, change):
    """(stage, what happens next) for a change, judged only by what is merged to main."""
    ref = repo.main_ref
    if repo.show(ref, path(change, "intent")) is None:
        if repo.read(path(change, "intent")) is None:
            return "plan", f"no intent yet: run /intent {change}"
        return "plan", "intent.md awaits the product owner: finish it, open a PR and get it merged"
    spec = repo.show(ref, path(change, "spec"))
    if spec is None:
        return "design", f"intent accepted: run /spec {change}"
    concerns = open_concerns(spec)
    if concerns:
        return "design", f"{len(concerns)} unresolved concern(s) in the merged spec: resolve them with the policy owners"
    merged_plan = repo.show(ref, path(change, "plan"))
    here = repo.change_id == change and repo.read(path(change, "plan"))
    if not merged_plan and not here:
        return "build", f"spec accepted: run /plan-change {change}"
    if frontmatter(spec).get("risk") == "high" and not merged_plan:
        return "build", "high risk: plan.md must be merged by a tech lead before any code"
    return "build", f"plan accepted: run /build-change {change} on branch change/{change}"


def queue(repo):
    """Stages whose input was just accepted and which sdlc.json lets run unattended."""
    enabled, ready = repo.config["automation"], []
    for change in changes(repo):
        intent, spec, plan = (repo.show(repo.main_ref, path(change, k)) for k in ("intent", "spec", "plan"))
        if not intent:
            continue
        if spec is None:
            if enabled["spec"]:
                ready.append({"id": change, "stage": "spec", "skill": "spec", "branch": f"spec/{change}"})
        elif open_concerns(spec):
            continue
        elif plan is None:
            if enabled["plan"]:
                ready.append({"id": change, "stage": "plan", "skill": "plan-change", "branch": f"plan/{change}"})
        elif enabled["build"] and frontmatter(spec).get("risk") == "routine":
            ready.append({"id": change, "stage": "build", "skill": "build-change", "branch": f"change/{change}"})
    return ready
