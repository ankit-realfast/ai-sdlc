---
name: intent
description: "Turn an idea, ticket, incident or scan finding into intent/<id>/intent.md, the file that starts every change. Use when someone describes a problem or a feature they want, before any design or code."
argument-hint: "[what you want, or an id]"
---
# Capture an intent

Input: $ARGUMENTS

The originator may not be an engineer. Use their words, and never ask them to use git.

1. Pick a short id such as `claims-status`. Before asking anything, run `git switch -c intent/<id>` from an up-to-date main, then `python -m sdlc new intent <id>`. This stamps `started`, which measures the time from first conversation to committed intent, so do it first.
2. Interview like an analyst, a few questions at a time: what they cannot do today, who is affected and how often, what better looks like, constraints, what is out of scope, and how they would know it worked. Stop once the idea is concrete.
3. Fill in the file. Set `author` to the originator, not to whoever runs the session. Set `source`. If a ticket or requirements tool holds the record, put its id in `record`.
4. Keep facts apart from guesses: anything nobody confirmed goes under Open questions. Do not design a solution.
5. Show the originator the result and correct what they say you misunderstood.
6. Commit it, push the branch and open a pull request for the product owner. Merging accepts the intent; closing with a reason rejects it. Never merge it yourself.
