"""Entry point for every hook: python run.py <pre-tool|post-tool|stop|session-start>."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from sdlc.hooks import main

    main(sys.argv[1])
except Exception as error:  # a gate that cannot run must not let the action through
    print(f"SDLC hook failed, so the action is blocked: {error!r}", file=sys.stderr)
    sys.exit(2)
