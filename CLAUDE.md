# <<Product name>>
<<One sentence: what this is and who uses it.>>

## Commands
- Build: <<command>> (must finish with "<<healthy output>>")
- Test: `python -m sdlc verify` (runs build, lint and test from sdlc.json; every step must end with `exit: 0`)
- Run: <<command that starts the app>>

## Conventions
- <<The few rules a new joiner needs on day one.>>

## Architecture
- <<Which folder holds what.>>

## How work moves
Each change has a folder, `intent/<id>/`, and each stage commits the file the next one reads: `intent.md`, `spec.md`, `plan.md`, then the code. Merging to main is approval, and only people merge.
- New idea: `/intent`. Accepted intent: `/spec <id>`. Accepted spec: `/plan-change <id>`. Accepted plan: `/build-change <id>`.
- Small bug: `/fix-bug`, with a failing test committed first.
- `python -m sdlc status` shows where every change stands.
- When a gate blocks you, do what it says or say which person has to act. Do not work around it.
- When the work departs from plan.md, update plan.md in the same commit.

## Verifying your work
Run `python -m sdlc verify` before reporting any task complete, and show the output. If a test fails, fix the code, not the test. Never skip or delete a failing test.

## Things Claude gets wrong
- <<Add a line the second time a mistake happens (see /learn). Keep this file under a page.>>
