---
name: add-eval
description: "Add a regression eval for the agent configuration. Use after an incident, a security fix, a repeated mistake, or accepted work worth keeping as a benchmark."
argument-hint: "<incident, PR or behavior>"
---
# Add an eval for $ARGUMENTS

Evals test the configuration that steers the agent: `CLAUDE.md`, skills, hooks and the model. The suite aims for 20 to 50 cases taken from real work.

1. Start from something that happened: the task as it was asked, and the outcome that was accepted.
2. Create `evals/cases/<id>.json` with the format in `evals/README.md`. Set `origin` to the incident, pull request or scan it came from.
3. Write checks that define acceptable: tests pass, behavior unchanged, policy followed. Check the result, not the wording.
4. Prove it discriminates. Run `python -m sdlc evals <id>`, then remove the instruction that should make it pass and run it again. If it still passes, it tests nothing. This calls Claude and costs money, so say so first.
5. Retire cases that every model now passes without the configuration.
