# Review instructions

## Passes
Run three passes and tag each finding with its pass:
- Bugs: logic errors, broken edge cases, subtle regressions
- Security: injection risks, authentication gaps, personal data in logs, secrets
- Compliance: the change matches spec.md, plan.md, the policy skills and our design principles

## What Important means here
Reserve Important for findings that would break behavior, leak data or breach a policy. Style and naming are nits. When a policy is breached, name it.

## Cap the nits
Report at most five nits per review. Give the rest as a count.

## Do not report
Generated files under src/gen/, and anything CI already enforces.

## Also say
- Whether this change makes a line in CLAUDE.md outdated.
- Whether a finding repeats one from an earlier review. If so, the correction belongs in CLAUDE.md (see /learn).

## Who decides
Findings do not approve or block. A code owner judges intent and risk, and approves.
