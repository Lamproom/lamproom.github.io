"""Fail when docs/ differs from what is committed (after `make build`).

The pre-push hook runs this so a push never leaves Pages serving a site
older than its sources.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = subprocess.run(["git", "status", "--porcelain", "--", "docs"], cwd=ROOT, capture_output=True, text=True).stdout
if out.strip():
    print("error: docs/ differs from a fresh build: commit it (make deploy does)")
    sys.exit(1)
