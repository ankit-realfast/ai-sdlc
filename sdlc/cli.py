"""python -m sdlc <command>"""
import argparse
import json
import sys

from sdlc import artifacts, deploy, detect, doctor, evals, gates, metrics, review
from sdlc.repo import Repo
from sdlc.verify import run_all


def _parser():
    parser = argparse.ArgumentParser(prog="sdlc", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="every change and what happens next").add_argument("--json", action="store_true")
    new = sub.add_parser("new", help="create an artifact from its template")
    new.add_argument("kind", choices=list(artifacts.SECTIONS))
    new.add_argument("id")
    check = sub.add_parser("check", help="run every gate on this branch's diff")
    check.add_argument("--base", help="compare with this ref (default: main)")
    check.add_argument("--worktree", action="store_true", help="include uncommitted files")
    sub.add_parser("verify", help="run the build, lint and test commands")
    sub.add_parser("metrics", help="the playbook's measures").add_argument("--no-github", action="store_true")
    bands = sub.add_parser("detect", help="check control bands")
    bands.add_argument("band", nargs="*", help="file names in bands/ (default: every enabled band)")
    suite = sub.add_parser("evals", help="run the agent evals (calls Claude, costs money)")
    suite.add_argument("case", nargs="*")
    suite.add_argument("--model")
    sub.add_parser("queue", help="stages the automation settings allow to start now (JSON)")
    sub.add_parser("render-review", help="turn review findings (JSON on stdin) into a comment")
    sub.add_parser("doctor", help="list the setup that is still missing")
    for action in ("deploy", "rollback", "env-status"):
        command = sub.add_parser(action)
        command.add_argument("environment")
        if action == "deploy":
            command.add_argument("version")
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        return _run(Repo(), args)
    except (RuntimeError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


def _run(repo, args):
    if args.command == "status":
        rows = [dict(zip(("id", "stage", "next"), (c, *artifacts.next_step(repo, c)))) for c in artifacts.changes(repo)]
        if args.json:
            print(json.dumps(rows))
        else:
            print("\n".join(f"{r['id']}  [{r['stage']}]  {r['next']}" for r in rows) or "no changes on main yet")
    elif args.command == "new":
        print(artifacts.create(repo, args.kind, args.id))
    elif args.command == "check":
        base = repo.merge_base(args.base)
        if not base:
            raise RuntimeError(f"no common history with {args.base or repo.main}")
        found = gates.check_diff(repo, base, args.worktree)
        print("\n".join(f"- {f}" for f in found) or "every gate passed")
        return bool(found)
    elif args.command == "verify":
        failures = run_all(repo)
        print((repo.root / ".sdlc" / "evidence.log").read_text(encoding="utf-8"))
        return bool(failures)
    elif args.command == "metrics":
        print(json.dumps(metrics.collect(repo, not args.no_github), indent=2))
    elif args.command == "detect":
        folder = repo.root / "bands"
        files = [folder / b for b in args.band] or [f for f in sorted(folder.glob("*.yaml")) if detect.load(f).get("enabled", True)]
        print(json.dumps([detect.check(repo, f) for f in files]))
    elif args.command == "evals":
        report = evals.run_suite(repo, args.case, args.model)
        print(json.dumps(report, indent=2))
        return report["pass_rate"] < report["threshold"]
    elif args.command == "queue":
        print(json.dumps(artifacts.queue(repo)))
    elif args.command == "render-review":
        print(review.render(json.load(sys.stdin)))
    elif args.command == "doctor":
        todo = doctor.report(repo)
        print("\n".join(f"- {t}" for t in todo) or "ready")
        return bool(todo)
    else:
        action = args.command.removeprefix("env-")
        ok, output = deploy.run(repo, action, args.environment, getattr(args, "version", ""))
        print(output)
        return not ok
    return 0
