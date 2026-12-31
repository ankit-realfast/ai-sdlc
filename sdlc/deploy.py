"""Deploy, status and rollback: one function for the MCP server, the CLI and the pipeline."""
import os
import subprocess

from sdlc.gates import check_deploy
from sdlc.repo import frontmatter


def run(repo, action, env, version=""):
    """Returns (ok, output). The hook has already asked a person where the gate says `ask`."""
    decision = check_deploy(repo, action, env, version)
    if decision.verdict == "deny":
        return False, decision.reason
    command = repo.config["environments"][env].get(action)
    if not command:
        return False, f"No `{action}` command is configured for {env} in sdlc.json."
    release = frontmatter(repo.show(repo.main_ref, f"releases/{version}.md")) if version else {}
    result = subprocess.run(command, shell=True, cwd=repo.root, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", stdin=subprocess.DEVNULL,
                            env={**os.environ, "SDLC_ENVIRONMENT": env, "SDLC_VERSION": version, "SDLC_COMMIT": release.get("commit", "")})
    return result.returncode == 0, (result.stdout + result.stderr)[-8000:]
