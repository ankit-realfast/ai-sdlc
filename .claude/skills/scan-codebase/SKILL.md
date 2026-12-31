---
name: scan-codebase
description: "Scan the codebase for vulnerabilities, validate each finding and route it. Used by the weekly Scan workflow, or on request for a security review of the whole repository or a directory."
argument-hint: "[path]"
---
# Security scan

Scope: $ARGUMENTS (the whole repository when empty). You have read-only tools.

1. Map the entry points and trust boundaries first. Look for what static analysis misses: missing authorization, unsafe flows across files, logic flaws, secrets in logs.
2. Validate before reporting. For each candidate, trace the path from attacker-controlled input to impact, then try to prove yourself wrong. Drop what does not survive.
3. Read `scans/dismissed.json`, and skip a finding that was dismissed, unless the code it covers has changed.
4. Report each finding with its file and line, severity, confidence, the attack in one sentence, and the fix. Say whether the fix fits in one pull request.

Findings that fit in one pull request go to `/fix-bug`. Anything wider goes to `/intent` with `source: scan`. When a fix ships, run `/add-eval` for its vulnerability class.
