"""Run the same checks as CI (ruff, mypy, pytest) and print a short summary.

Built for Claude Code loops: a script is cheaper than reasoning through the steps every
iteration, and only failing output is printed, so a green run costs a few lines of context.

    .venv\\Scripts\\python scripts\\verify.py            # ruff + mypy + pytest
    .venv\\Scripts\\python scripts\\verify.py --fast     # ruff + pytest (skip mypy)
    .venv\\Scripts\\python scripts\\verify.py --cloud    # also run `npm test` in cloud/
    .venv\\Scripts\\python scripts\\verify.py -k store   # pass a -k filter to pytest

Exit code is 0 only when every step passed.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAIL_LINES = 40  # lines of output shown for a failing step


def _step(name: str, cmd: list[str], cwd: Path = ROOT) -> bool:
    start = time.monotonic()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    secs = time.monotonic() - start
    out = (proc.stdout + proc.stderr).strip().splitlines()
    if proc.returncode == 0:
        last = out[-1] if out else ""
        print(f"PASS {name} ({secs:.1f}s) {last}")
        return True
    print(f"FAIL {name} ({secs:.1f}s) exit={proc.returncode}")
    for line in out[-TAIL_LINES:]:
        print(f"  {line}")
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fast", action="store_true", help="skip mypy")
    ap.add_argument("--cloud", action="store_true", help="also run npm test in cloud/")
    ap.add_argument("-k", dest="keyword", help="pytest -k expression")
    args = ap.parse_args()

    py = sys.executable
    steps: list[tuple[str, list[str], Path]] = [("ruff", [py, "-m", "ruff", "check", "src", "tests", "scripts"], ROOT)]
    if not args.fast:
        steps.append(("mypy", [py, "-m", "mypy"], ROOT))
    pytest_cmd = [py, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
    if args.keyword:
        pytest_cmd += ["-k", args.keyword]
    steps.append(("pytest", pytest_cmd, ROOT))
    if args.cloud:
        npm = shutil.which("npm")
        if npm is None:
            print("FAIL npm (not found on PATH)")
            return 1
        steps.append(("cloud npm test", [npm, "test", "--silent"], ROOT / "cloud"))

    ok = True
    for name, cmd, cwd in steps:
        ok = _step(name, cmd, cwd) and ok
    print("ALL PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
