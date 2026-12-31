---
name: split-work
description: "Split an accepted plan into tasks that can run as parallel Claude Code sessions in separate worktrees. Use when a plan has independent parts and the engineer wants to run several sessions."
argument-hint: "<change id>"
---
# Split $ARGUMENTS across sessions

1. Read `intent/$0/plan.md`. Group the steps so that no two groups change the same file. Steps that share a file, or that depend on each other's output, stay in one session.
2. If there is only one group, say so and stop.
3. Commit the plan first. Then give the engineer one command per group: `claude --worktree $0--<task>`. Its branch, `worktree-$0--<task>`, is governed by the same spec and plan. If the plan is only on `change/$0`, each session starts by merging that branch.
4. For each group, write the opening prompt: its steps, its files and its proof.
5. Suggest two or three sessions at most. The limit is how many streams one person can review properly.
6. Name the order in which to merge the task branches into `change/$0`. That branch gets the one pull request.
