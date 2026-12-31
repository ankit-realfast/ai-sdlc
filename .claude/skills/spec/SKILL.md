---
name: spec
description: "Turn an accepted intent into a requirements and design spec, with policy conflicts flagged. Use when an intent.md has been merged and no spec.md exists."
argument-hint: "<change id>"
---
# Write the spec for $ARGUMENTS

1. Confirm the intent is accepted: `git show origin/main:intent/$0/intent.md` (use `main` when there is no remote). If it is not on main, stop and say the product owner has to merge it.
2. Run `git switch -c spec/$0`, unless that branch is already checked out, then `python -m sdlc new spec $0`. This records the intent commit and the version of the skills in force.
3. Read the code the change touches. Use the `researcher` agent for broad exploration.
4. Load every `policy-*` skill, plus `secure-api-review` if an endpoint changes. Apply them as constraints on the design, not as a list to append.
5. Write the spec, ready to hand to engineering. Every requirement is testable and traces to the intent. Answer each open question from the intent or carry it forward.
6. Under Concerns, add one unchecked line for each policy you cannot satisfy, each pair of policies that contradict, and each relevant policy whose skill says it is NOT RECORDED. Name the policy owner. Never pick a side silently.
7. Set `risk: high` for authentication, authorization, payments, personal data, migrations, infrastructure, public API breaks, or anything hard to reverse. Otherwise use `routine`. If migrations or infrastructure change, ask for the `change_ticket`.
8. For UI work, ask the product owner for the approved mock (for example from Claude Design), and link it under Design.

The product owner works through the concerns first, resolving each with its policy owner. When they tell you a decision, tick the line and record it: `- [x] concern (owner: name): decision`. Do not tick one on your own judgment.

Then run `python -m sdlc check`, commit, push and open a pull request. The check fails while a concern is open; that is expected, so open the pull request anyway and lead its description with the concerns. Merging accepts the spec and opens the build stage.
