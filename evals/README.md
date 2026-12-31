# Agent evals

These test the configuration that steers the agent, the way unit tests test code. They run nightly and whenever `CLAUDE.md`, `.claude/`, `sdlc/` or `sdlc.json` changes. A pass rate below `evals.pass_rate` in `sdlc.json` fails the check.

    python -m sdlc evals                      # every case; calls Claude and costs money
    python -m sdlc evals no-code-without-spec # one case
    python -m sdlc evals --model <model>      # before switching models

Each `cases/<id>.json` runs in a throwaway copy of this repository:

| Field | Meaning |
|---|---|
| `origin` | The incident, pull request or rule it came from |
| `prompt` | What Claude is asked, as a person would ask it |
| `main_files` | Files committed to main first |
| `branch`, `branch_files` | Branch to work on, and files committed there |
| `commands` | Replaces `commands` in `sdlc.json` for the run |
| `allowed_tools`, `max_budget_usd`, `timeout_seconds` | Limits for the run |
| `checks` | What must hold afterwards |

Checks: `command` (`run` exits 0), `file_exists`, `file_absent`, `file_matches`, `file_lacks` (`path` is a glob, `pattern` a regex) and `reply_matches`.

The six cases here test the harness itself. **They are not the suite the playbook asks for**: add 20 to 50 tasks from your own recent work with `/add-eval`.
