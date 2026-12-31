# Playbook map

Every play in [The AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook), and what carries it out here. A test fails if a file linked below disappears.

**Enforced** means code decides. **Advisory** means Claude is told, and may not comply. **Yours** means the harness cannot do it for you.

## 1. Plan
| Playbook | Here | Strength |
|---|---|---|
| Brainstorm an idea into intent.md | [intent skill](../.claude/skills/intent/SKILL.md), [template](../templates/intent.md) | Advisory |
| Required sections, author and start time | [artifacts.py](../sdlc/artifacts.py), checked in [harness.yml](../.github/workflows/harness.yml) | Enforced |
| Product owner accepts by merging | [CODEOWNERS](../.github/CODEOWNERS) and branch protection | Yours, then enforced |
| Contributors without git | GitHub connector in claude.ai or Cowork ([setup](../docs/setup.md)) | Yours |

## 2. Design
| Playbook | Here | Strength |
|---|---|---|
| Requirements and design in one session | [spec skill](../.claude/skills/spec/SKILL.md), [template](../templates/spec.md) | Advisory |
| Policies as skills | [brand](../.claude/skills/policy-brand/SKILL.md), [security](../.claude/skills/policy-security/SKILL.md), [compliance](../.claude/skills/policy-compliance/SKILL.md), [UX](../.claude/skills/policy-ux/SKILL.md), [API security](../.claude/skills/secure-api-review/SKILL.md) | Advisory; the first four are empty until you record them |
| Concerns resolved before engineering starts | `open_concerns` in [gates.py](../sdlc/gates.py) | Enforced |
| Intent, prompt and skill versions on record | `intent_commit` and `skills_commit` in the spec | Enforced |
| Accepted intent triggers the spec | [loop.yml](../.github/workflows/loop.yml), off by default | Enforced once on |
| Front-end mocks | Claude Design, linked from the spec | Yours |

## 3. Build
| Playbook | Here | Strength |
|---|---|---|
| Start in plan mode | `defaultMode` in [settings.json](../.claude/settings.json), [plan-change skill](../.claude/skills/plan-change/SKILL.md) | Default |
| No code without an accepted plan | `check_edit` in [gates.py](../sdlc/gates.py) | Enforced |
| High risk goes to a tech lead | `risk: high` needs a merged plan | Enforced |
| Plan and code stay in step | `unplanned` in [artifacts.py](../sdlc/artifacts.py), run by the Stop hook and CI | Enforced |
| Auto mode for routine work | [build-change skill](../.claude/skills/build-change/SKILL.md) behind the same gates ([how](../README.md)) | Your choice |
| Source of truth and record links | `source_of_truth` in [sdlc.json](../sdlc.json) | Enforced |
| CLAUDE.md | [CLAUDE.md](../CLAUDE.md), [learn skill](../.claude/skills/learn/SKILL.md) | Advisory |
| Skills as institutional knowledge | [write-policy skill](../.claude/skills/write-policy/SKILL.md) | Advisory |
| Guardrail hooks: protected paths, formatter, secrets | [hooks.py](../sdlc/hooks.py), [run.py](../.claude/hooks/run.py) | Enforced |
| Parallel sessions | [split-work skill](../.claude/skills/split-work/SKILL.md) | Advisory |
| Subagents | [verifier](../.claude/agents/verifier.md), [simplifier](../.claude/agents/simplifier.md), [researcher](../.claude/agents/researcher.md) | Advisory |

## 4. Test
| Playbook | Here | Strength |
|---|---|---|
| One command to check the work | [verify.py](../sdlc/verify.py), `commands` in [sdlc.json](../sdlc.json) | Enforced |
| Verification is part of done | Stop hook in [hooks.py](../sdlc/hooks.py) | Enforced, up to 5 attempts, then it tells you |
| Failing test first, then locked | [fix-bug skill](../.claude/skills/fix-bug/SKILL.md), `_fix_gate` in [gates.py](../sdlc/gates.py) | Enforced on `fix/` branches |
| Evals on every configuration change | [evals.py](../sdlc/evals.py), [agent-evals.yml](../.github/workflows/agent-evals.yml), [cases](../evals/README.md) | Enforced; 6 starter cases |
| Every incident becomes an eval | [add-eval skill](../.claude/skills/add-eval/SKILL.md) | Advisory |

## 5. Deploy
| Playbook | Here | Strength |
|---|---|---|
| Review policy | [REVIEW.md](../REVIEW.md) | Advisory |
| Automatic review of every PR, with a severity tally | [review.yml](../.github/workflows/review.yml), [review.py](../sdlc/review.py), [reviewer](../.claude/agents/reviewer.md), [review-change skill](../.claude/skills/review-change/SKILL.md) | Runs always, never approves |
| @claude fixes comments; PR looked after until green | [claude-mentions.yml](../.github/workflows/claude-mentions.yml), [babysit-pr skill](../.claude/skills/babysit-pr/SKILL.md) | Advisory |
| The agent cannot approve, merge or push to main | `_git_command` and `_gh_command` in [gates.py](../sdlc/gates.py), and branch protection | Enforced |
| Hooks as approval gates | allow, ask and deny in [gates.py](../sdlc/gates.py) | Enforced |
| Managed settings for regulated teams | [managed-settings.json](../managed/managed-settings.json) | Yours to deploy |
| Claude in the pipeline, sandboxed | [claude action](../.github/actions/claude/action.yml): no write token; [open-pr action](../.github/actions/open-pr/action.yml) publishes | Enforced |
| Failed build triage | [triage-failure.yml](../.github/workflows/triage-failure.yml), [triage-build skill](../.claude/skills/triage-build/SKILL.md) | Runs always |
| Deployment through MCP, tiered by environment | [mcp_server.py](../sdlc/mcp_server.py), [.mcp.json](../.mcp.json), [deploy.yml](../.github/workflows/deploy.yml) | Enforced |
| Production needs a named release authorization | `check_deploy` in [gates.py](../sdlc/gates.py), [template](../templates/release.md), [release skill](../.claude/skills/release/SKILL.md) | Enforced |
| Rehearsed rollback | [rollback-drill.yml](../.github/workflows/rollback-drill.yml) | Runs weekly once configured |

## 6. Maintain
| Playbook | Here | Strength |
|---|---|---|
| Deterministic detection, Western Electric rules | [detect.py](../sdlc/detect.py), [sources.py](../sdlc/sources.py) | Enforced |
| Tiers in version-controlled config | [CI failures](../bands/ci_test_failure_rate.yaml), [5xx](../bands/post_deploy_5xx.yaml), [PR cycle time](../bands/pr_cycle_time.yaml) | Enforced |
| A breach becomes intent.md | [monitor.yml](../.github/workflows/monitor.yml), [diagnose-breach skill](../.claude/skills/diagnose-breach/SKILL.md) | Runs hourly |
| Triage: fix now, schedule, dismiss | [triage-queue skill](../.claude/skills/triage-queue/SKILL.md) | Advisory |
| Independent confidence gate between stages | [stage-gate agent](../.claude/agents/stage-gate.md), run by [loop.yml](../.github/workflows/loop.yml) | Runs with the loop |
| Recurring security scans | [scan.yml](../.github/workflows/scan.yml), [scan-codebase skill](../.claude/skills/scan-codebase/SKILL.md), [dismissals](../scans/README.md) | Runs weekly |
| On call, and lessons kept | [incident skill](../.claude/skills/incident/SKILL.md), [lessons](../docs/lessons.md), Claude Tag ([setup](../docs/setup.md)) | Advisory |

## Measures
`python -m sdlc metrics` ([metrics.py](../sdlc/metrics.py)) reports what git, GitHub and the audit log can show.

| Stage | Reported by the command | Needs another system |
|---|---|---|
| Plan | Hours from conversation to intent; survival rate; intent edits after the spec | |
| Design | Hours from intent to spec; spec edits after the plan | |
| Build | First-pass merge share; rework per change; PR open to merge; CLAUDE.md and skill revisions | Sessions per engineer (OpenTelemetry); a new joiner's first merged PR |
| Test | First-pass CI rate; stops blocked as unverified; eval count (pass rates are in the Agent evals runs) | Change failure rate and escaped regressions (incident tracker) |
| Deploy | Time to first review; findings by severity and policy; gate decisions and waiting time; production deploys and failures | Escaped defects; time to restore |
| Maintain | Hours from breach to intent | Repeat incidents; scan findings against production findings |
