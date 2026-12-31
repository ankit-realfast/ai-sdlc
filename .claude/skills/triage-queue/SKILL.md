---
name: triage-queue
description: "Work through machine-written intents with the service owner, deciding fix now, schedule or dismiss. Use to triage findings from monitoring, incidents or scans."
---
# Triage the queue

1. List what is waiting: `gh pr list --search "head:intent/"`, and `python -m sdlc status`.
2. Present each finding in a few lines: evidence, impact, recommendation. Group duplicates.
3. The service owner decides. Product-facing findings go to the product owner instead.
   - Fix now: they merge the intent. Continue with `/fix-bug` or `/spec`.
   - Schedule: they merge it, with the date or milestone in the pull request.
   - Dismiss: close it with the reason. Then tune the source so it does not return: propose a change to the band in `bands/`, or add an entry to `scans/dismissed.json`.
4. Once a fix has shipped, check that an eval exists for it. If not, run `/add-eval`.
