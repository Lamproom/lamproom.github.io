"""Capture each app's --help screens into data/help/<repo>.json.

Runs the installed binaries (from lamproom-pkgbuilds), so run it after
installing a release: `make help`. tools/check.py fails when an installed
version no longer matches its capture.
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {"PATH": "/usr/bin:/bin", "NO_COLOR": "1", "TERM": "dumb", "COLUMNS": "100", "HOME": str(Path.home())}


def run(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=10, env=ENV)
    return (p.stdout or p.stderr).replace("\t", "    ").rstrip() + "\n"


def version(binary):
    out = run([binary, "--version"])
    m = re.search(r"\d+\.\d+\.\d+", out)
    return m.group(0) if m else out.strip()


def main():
    cfg = tomllib.loads((ROOT / "site.toml").read_text())
    only = set(sys.argv[1:])
    for a in cfg["app"]:
        if only and a["repo"] not in only:
            continue
        b = a["bin"]
        screens = [{"cmd": f"{b} --help", "text": run([b, "--help"])}]
        for sub in a.get("help", []):
            screens.append({"cmd": f"{b} {sub} --help", "text": run([b, sub, "--help"])})
        out = {"bin": b, "version": version(b), "screens": screens}
        (ROOT / "data/help" / f"{a['repo']}.json").write_text(json.dumps(out, indent=1) + "\n")
        print(f"{a['repo']}: {b} {out['version']}, {len(screens)} screen(s)")


if __name__ == "__main__":
    main()
