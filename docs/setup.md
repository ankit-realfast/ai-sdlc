# Setup

`python -m sdlc doctor` lists what is still missing. Work through this once per repository.

## 1. The repository
1. Requirements: Python 3.10+ available as `python`, git, the GitHub CLI, and Claude Code 2.1.295 or later. On older versions a crashed gate lets the action through.
2. Commit the harness to `main` and push it to GitHub.
3. In `sdlc.json`, set your source, test, protected and ticketed paths, and your build, lint, test and format commands.
4. Run `/init`, then merge its findings into `CLAUDE.md`. Fill every `<<placeholder>>`, and keep it under a page.
5. Run `/write-policy` with the owner of each policy.

To add this to an existing product, copy everything here into it, and merge by hand any file you already have.

## 2. GitHub
The hooks guide Claude on one machine. These settings are what nobody can bypass:

1. Protect `main`: require a pull request, an approval, **review from Code Owners** and the `gates` and `verify` checks. Block force pushes and allow no bypass.
2. Replace the teams in `.github/CODEOWNERS`.
3. Create the environments `development`, `staging`, `production` and `production-rollback`. Add the release managers as **required reviewers** on `production`.
4. Add the secret `ANTHROPIC_API_KEY`.
5. Add the secret `SDLC_BOT_TOKEN`: a GitHub App or fine-grained token for a bot account, with contents, pull requests and issues write on this repository only. It must not be a code owner or able to bypass protection. Pull requests opened with it trigger CI, which the default `GITHUB_TOKEN` does not.

## 3. Deployment
Fill `environments` in `sdlc.json`. Each command receives `SDLC_ENVIRONMENT`, `SDLC_VERSION` and, for an authorized release, `SDLC_COMMIT`. Rehearse a staging rollback before you add `rollback-deploy` to `approved_runbooks`: that entry lets the Monitor workflow roll production back with nobody present.

## 4. Turning on the loop
Run each stage by hand first. Then set `automation.spec`, `automation.plan` and `automation.build` to true one at a time, as you come to trust each. Every stage still ends in a pull request that a person merges.

## 5. Regulated teams
`managed/managed-settings.json` is the playbook's example plus these hooks. It is a starting point, not a recommendation. It blocks project hooks, so the harness has to run from a copy engineers cannot edit: install this repository read-only at `/opt/ai-sdlc`, change the paths if yours differ, and deploy the file through MDM or the admin console. Replace the example domains, and add the `deploy` server to your managed MCP configuration. Managed hooks also run when Claude starts in a subfolder, which project hooks may not.

## 6. Outside this repository
- **Contributors who do not use git:** give them the GitHub connector in claude.ai or Cowork, and the intent skill.
- **Claude Security** (hosted scans; Claude Enterprise, github.com only): connect the repository, set a spending limit and a weekly schedule, then delete `scan.yml`.
- **Claude Tag** (Claude in Slack): add it to the incident channel, and point it at the incident skill and `docs/lessons.md`.
- **OpenTelemetry:** set the `env` block from the managed settings to export sessions and hook decisions. The local log is `.sdlc/audit.jsonl`.
- **Jira, ServiceNow or a requirements tool:** set `source_of_truth` to `legacy` or `linked` for the artifacts it holds. CI then requires a `record` id. Connect the tool over MCP so that Claude can read and update it.

## What the gates cannot do
- The shell gate reads commands, and a determined script can hide a write from it. The Stop hook and CI check the resulting diff, so treat the required checks as the real boundary.
- Anyone can turn off project hooks on their own machine. Managed settings prevent that.
- Without a remote, approval is read from local `main`, which nothing protects.
