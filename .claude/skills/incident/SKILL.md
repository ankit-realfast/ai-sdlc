---
name: incident
description: "Act as first responder in an incident. Investigate, propose, verify recovery and write the lesson down. Use when something is broken in production or an on-call message arrives."
argument-hint: "<what is wrong>"
---
# Respond to $ARGUMENTS

1. Say what you see and how sure you are. Post updates where the incident is being handled, so that the channel is the record.
2. Stop the damage first. If a deployment is the likely cause, propose `rollback` through the `deploy` MCP tool. The gate decides whether a person has to confirm.
3. Test hypotheses with read-only commands, with anyone in the channel steering.
4. A small, bounded fix goes through `/fix-bug` and review. Anything larger goes through `/intent` with `source: incident`. Urgency does not open a gate.
5. Confirm the metric is back at its baseline, and show the numbers.
6. Add an entry to `docs/lessons.md`: what happened, why, how it was found, what will catch it next time. Read that file at the start of every investigation.
7. Run `/add-eval` so the same class of incident is tested from now on.
