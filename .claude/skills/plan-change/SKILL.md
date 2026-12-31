---
name: plan-change
description: "Plan the implementation of an accepted spec as plan.md, before any code. Use when a spec has been merged and work is about to start."
argument-hint: "<change id>"
---
# Plan $ARGUMENTS

Work in plan mode, so nothing changes until the engineer accepts. Do not write code in this skill.

1. Read `intent/$0/intent.md` and `intent/$0/spec.md` from main. If the spec is missing or has unchecked concerns, stop.
2. Explore the code the spec touches.
3. Interview the engineer about anything the spec leaves open.
4. Propose a plan that names the files that change, the order of the work and the tests that prove it. State what the change could break, which step is riskiest, and which options you rejected and why.
5. Iterate until an engineer who never saw this conversation could implement it from the plan alone. Have the `stage-gate` agent try to find what is missing.
6. After acceptance, run `git switch -c change/$0` (`plan/$0` when the spec says `risk: high`), then `python -m sdlc new plan $0`, fill it in and commit it.

`Files that change` is enforced. List every source and test file as a bullet that starts with a backticked path or glob. An edit outside the list fails the check until the plan is updated.

A routine plan is accepted by the engineer. A high-risk plan goes in its own pull request, and a tech lead or architect merges it before any code is written.
