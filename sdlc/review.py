"""The shape of an automated review, and how it is shown on a pull request."""
from collections import Counter

SCHEMA = {
    "type": "object", "required": ["summary", "findings", "nits_not_listed"],
    "properties": {
        "summary": {"type": "string"},
        "nits_not_listed": {"type": "integer"},
        "claude_md_outdated": {"type": "string"},
        "findings": {"type": "array", "items": {
            "type": "object", "required": ["pass", "severity", "file", "line", "problem", "fix"],
            "properties": {
                "pass": {"enum": ["bugs", "security", "compliance"]}, "severity": {"enum": ["important", "nit"]},
                "file": {"type": "string"}, "line": {"type": "integer"},
                "problem": {"type": "string"}, "fix": {"type": "string"},
                "policy": {"type": "string"}, "repeat": {"type": "boolean"}}}},
    },
}


def render(result):
    findings = sorted(result["findings"], key=lambda f: f["severity"] != "important")
    tally = Counter(f["severity"] for f in findings)
    policy = sum(bool(f.get("policy")) for f in findings)
    # The first line is machine-readable: sdlc metrics and merge gates read it.
    lines = [f"<!-- sdlc-review important={tally['important']} nit={tally['nit'] + result['nits_not_listed']} policy={policy} -->",
             f"### Claude review: {tally['important']} important, {tally['nit'] + result['nits_not_listed']} nits", "", result["summary"], ""]
    for f in findings:
        notes = "".join([f" Policy: {f['policy']}." if f.get("policy") else "",
                         " Seen before: run `/learn`." if f.get("repeat") else ""])
        lines.append(f"- **{f['severity']}** ({f['pass']}) `{f['file']}:{f['line']}` {f['problem']} **Fix:** {f['fix']}{notes}")
    if result["nits_not_listed"]:
        lines.append(f"- and {result['nits_not_listed']} more nits")
    if result.get("claude_md_outdated"):
        lines += ["", f"CLAUDE.md looks outdated: {result['claude_md_outdated']}"]
    return "\n".join([*lines, "", "Findings inform the code owner. They do not approve or block."])
