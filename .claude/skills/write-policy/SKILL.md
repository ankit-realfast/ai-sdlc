---
name: write-policy
description: "Turn a written policy into a skill, or update one after the policy changes. Use when a standard is enforced inconsistently or a policy skill is NOT RECORDED."
argument-hint: "<policy name>"
---
# Record a policy as a skill: $ARGUMENTS

1. Get the policy owner's name and the written source of truth. Without both, stop: a skill must not invent policy.
2. Pick one piece of knowledge. If it is a fact every session needs, it belongs in `CLAUDE.md` instead.
3. Write `.claude/skills/<name>/SKILL.md`. The description says when it applies, in the words people use for the task. The body gives specific, checkable rules, with the owner and a link to the source. Remove every NOT RECORDED marker.
4. Decide what has to hold without exception. A skill is advisory, so list those rules and propose the deterministic check behind each one: a path rule in `sdlc.json`, a gate in `sdlc/gates.py` with a test, or a CI step.
5. Test the trigger: ask for the task in three different ways in fresh sessions and confirm the skill loads each time. Add an eval in `evals/cases/` that fails without the skill.
6. Open a pull request with the policy owner as reviewer, and add them to `.github/CODEOWNERS` for that folder.
