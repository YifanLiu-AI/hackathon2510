"""Exercise gestures and the console from any directory, with no camera or Python packages."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js 22+ is required to run the page tests")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    for command in (
        [sys.executable, "-B", "scripts/build_practice.py", "--check"],
        [node, "scripts/preview.cjs", "--check"],
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
        [node, "--test", "tests/practice.test.cjs", "tests/controller.test.cjs"],
    ):
        subprocess.run(command, cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
