---
name: release
description: "Prepare a release up to the production gate, with notes, evidence and the authorization file for the release manager. Use when asked to release or ship a version."
argument-hint: "<version>"
disable-model-invocation: true
---
# Prepare release $ARGUMENTS

You take the release up to the production gate. The release manager takes it through.

1. Pick the commit on main. Confirm its checks are green with `gh run list --commit <sha>`.
2. Deploy it to staging with the `deploy` MCP tool and confirm health with `status`.
3. Check when rollback was last rehearsed (the Rollback drill workflow). If that was over a month ago, or it failed, say so prominently.
4. On branch `release/$0`, copy `templates/release.md` to `releases/$0.md` and fill in the version, the full commit SHA, what ships, the evidence and the rollback. Leave `approved_by` empty: it is the release manager's to write.
5. Open the pull request. The release manager adds their name and merges, which is the authorization.
6. After the merge, and only when asked, call the `deploy` tool for production with the version. A person confirms it. Then check `status`, and compare the error rate with its baseline.
