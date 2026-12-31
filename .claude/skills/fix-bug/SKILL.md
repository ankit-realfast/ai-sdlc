---
name: fix-bug
description: "Fix a small bug test-first: a failing test is committed and locked before the code changes. Use for a bug whose fix fits in one pull request. Larger problems start with /intent."
argument-hint: "<bug or ticket>"
---
# Fix $ARGUMENTS

1. Run `git switch -c fix/<id>` from an up-to-date main, unless a fix/ branch is already checked out. On this branch the gates want a committed failing test instead of a spec and plan.
2. Reproduce the bug as a test in a new test file. Run it, and confirm it fails for the reason you expect, not because of a typo or a missing import. Show the output.
3. Commit that test on its own. It is now locked: neither it nor any existing test can be edited on this branch.
4. Change the code until the test passes. Fix the cause. If the test turns out to be wrong, tell the engineer instead of working around it.
5. Run `python -m sdlc check` and `python -m sdlc verify`, then open a pull request with the failing and the passing output.
6. If the fix spreads past a handful of files or changes intended behavior, stop and write it up with `/intent`.
