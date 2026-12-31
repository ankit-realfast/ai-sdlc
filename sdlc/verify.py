"""Run the project's own build, lint and test commands and keep the output as evidence."""
import subprocess
from datetime import datetime, timezone

STEPS = ("build", "lint", "test")


def run_all(repo):
    failures, evidence = [], []
    for step in STEPS:
        command = repo.config["commands"].get(step)
        if not command:
            continue
        try:
            result = subprocess.run(command, shell=True, cwd=repo.root, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=repo.config["verify_timeout_seconds"],
                                    stdin=subprocess.DEVNULL)
            code, output = result.returncode, result.stdout + result.stderr
        except subprocess.TimeoutExpired:
            code, output = "timeout", ""
        evidence.append(f"$ {command}\n{output}\nexit: {code}\n")
        if code != 0:
            failures.append(f"{step} failed (`{command}`, exit {code}):\n{output[-2500:]}")
    log = repo.root / ".sdlc" / "evidence.log"
    log.parent.mkdir(exist_ok=True)
    log.write_text(f"{datetime.now(timezone.utc).isoformat()} {repo.branch}\n" + "\n".join(evidence), encoding="utf-8")
    return failures
