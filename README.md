# AI-native SDLC harness

[Anthropic's AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook) as working configuration for Claude Code: skills for judgment, hooks and CI for rules that must hold, subagents for independent checks, and git as the record.

## How it works

```text
intent.md ──merge──▶ spec.md ──merge──▶ plan.md ──accept──▶ code + tests ──review──▶ release
    ▲                                                                                   │
    └────────────── breach, incident or scan finding, written as a new intent ◀─────────┘
```

Each change has a folder, `intent/<id>/`. Each stage reads the previous file and commits the next. **Merging to `main` is approval**, and Claude is blocked from merging, so it cannot approve its own work.

| You want to | Run |
|---|---|
| Describe an idea or a problem | `/intent` |
| Turn an accepted intent into a spec | `/spec <id>` |
| Plan, then build | `/plan-change <id>`, `/build-change <id>` |
| Fix a small bug, failing test first | `/fix-bug` |
| Review, or finish, a pull request | `/review-change`, `/babysit-pr <number>` |
| Ship | `/release <version>` |
| Handle an incident, or the findings queue | `/incident`, `/triage-queue` |
| See where everything stands | `python -m sdlc status` |

Sessions start in plan mode. `/intent` and `/spec` write files, so switch modes with Shift+Tab, or start with `claude --permission-mode acceptEdits`. For routine builds, auto mode works behind the same gates.

## What is enforced

- No source edit without a merged spec, every concern resolved, and a plan. High-risk plans need a tech lead's merge.
- On a `fix/` branch, no source edit before a failing test is committed. After that, no test can be edited.
- No commit or push to `main`, no approving or merging, no force push, no skipped git hooks.
- No secrets in edits, no edits to generated code, and no migration without a change ticket.
- No production deploy without a merged release authorization and a person's confirmation.
- Claude cannot finish while the build, the tests or a gate is failing.

Hooks apply these as Claude works. CI applies the file rules again to the diff.

## Start

1. Follow [docs/setup.md](docs/setup.md). `python -m sdlc doctor` shows what is left.
2. Take one small, real change through every stage by hand.
3. Then turn on the automated loop, one stage at a time.

[docs/playbook-map.md](docs/playbook-map.md) traces every play to its files and says whether it is enforced, advisory or yours to do.

## Layout

| Path | Holds |
|---|---|
| `.claude/` | Skills, subagents, hook registration |
| `sdlc/` | The gates, CLI, metrics, detection, evals and deploy server |
| `sdlc.json` | Your paths, commands, environments and automation switches |
| `templates/` | Intent, spec, plan and release files |
| `bands/`, `evals/`, `scans/` | Control bands, agent evals, dismissed findings |
| `.github/` | Workflows and code owners |
| `managed/` | Example managed settings for regulated teams |
