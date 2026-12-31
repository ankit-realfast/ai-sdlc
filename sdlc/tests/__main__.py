"""python -m sdlc.tests: every test, spread over a few processes."""
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

from sdlc.tests import test_harness


def flatten(suite):
    for item in suite:
        yield from flatten(item) if isinstance(item, unittest.TestSuite) else [item.id()]


def run(ids):
    return subprocess.run([sys.executable, "-m", "unittest", *ids], capture_output=True, text=True)


tests = sorted(flatten(unittest.defaultTestLoader.loadTestsFromModule(test_harness)))
# Half the cores, so that several sessions can verify at once.
workers = max(2, min(8, (os.cpu_count() or 2) // 2))
with ThreadPoolExecutor(workers) as pool:
    results = list(pool.map(run, (tests[i::workers] for i in range(workers))))
failed = [r for r in results if r.returncode]
for result in failed:
    print(result.stdout + result.stderr)
print(f"{len(tests)} tests in {workers} processes: {'FAILED' if failed else 'OK'}")
sys.exit(bool(failed))
