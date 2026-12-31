---
name: learn
description: "Record a repeated mistake so it stops happening. Use when Claude makes the same mistake a second time, or when a review flags something it has flagged before."
argument-hint: "<the mistake>"
---
# Record a lesson: $ARGUMENTS

1. Confirm this is the second time: search past review comments, `docs/lessons.md` and the git history. If it is the first, only add a line to `docs/lessons.md`.
2. Put the correction where it will work:
   - a fact or convention every session needs: `CLAUDE.md`, under "Things Claude gets wrong"
   - a policy or procedure: the matching skill
   - something that must never happen again: a gate in `sdlc.json` or `sdlc/gates.py`, with a test
3. Write one line, stated as what to do. Remove anything it makes stale. `CLAUDE.md` stays under a page.
4. Add an eval when the mistake can be reproduced from a prompt (`/add-eval`).
