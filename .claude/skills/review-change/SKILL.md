---
name: review-change
description: "Review a branch or pull request against REVIEW.md, the spec and the plan. Use when asked to review a change here."
argument-hint: "[PR number or branch]"
---
# Review $ARGUMENTS

Use the `reviewer` agent, so the verdict does not inherit the assumptions of the session that wrote the code. Give it the branch or pull request and nothing about how the code came to be.

Report its findings by severity, with the passes from `REVIEW.md`. Findings inform the code owner; they do not approve or block. Never approve or merge.

If a finding repeats one from an earlier review, run `/learn`. If the change makes `CLAUDE.md` outdated, say which line.
