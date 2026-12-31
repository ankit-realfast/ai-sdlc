---
name: build-change
description: "Implement an accepted plan.md and open the pull request. Use when a change has a merged spec and an accepted plan."
argument-hint: "<change id>"
---
# Build $ARGUMENTS

1. Be on `change/$0`, or a worktree branch named `worktree-$0` or `worktree-$0--<task>`. Read the spec and the plan.
2. Follow the order of work. Write the tests the Proof section names along with the code.
3. State a target you can check yourself ("all tests in test_status.py pass"), then loop: run the check, read the output, fix the cause. For UI work, take a screenshot, compare it with the mock and adjust, two or three rounds.
4. When reality departs from the plan, update `plan.md` in the same commit and say why.
5. When the work passes, have the `simplifier` agent remove needless complexity, then have the `verifier` agent check behavior in a fresh context. Fix what it reports.
6. Run `python -m sdlc check` and `python -m sdlc verify`.
7. Commit, push and open a pull request. Link the intent folder, summarize how each requirement is met, and paste the verification output.

If a gate blocks you, do what it says or report what a person must do. Do not look for a way around it.
