"""Gate for the docs site (run by `make check` and the pre-push hook).

1. Every captured --help matches the version installed on this machine.
2. Every config key an app's code reads is named somewhere in its docs
   (README, packaging/examples, docs/*.md), so "every config key" stays true.
3. Every link and image in docs/ resolves, in-page anchors included.

Each problem prints an `error:` line; the exit code is the number of them.
"""

import html.parser
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITES = Path(os.environ.get("LAMPROOM_SITES", Path.home() / "Sites"))
OUT = ROOT / "docs"
errors = []


def err(msg):
    errors.append(msg)
    print(f"error: {msg}")


# ---------------------------------------------------------------- 1. help


def check_help(apps):
    for a in apps:
        f = ROOT / "data/help" / f"{a['repo']}.json"
        if not f.exists():
            err(f"{a['repo']}: no help capture (make help)")
            continue
        cap = json.loads(f.read_text())["version"]
        try:
            out = subprocess.run([a["bin"], "--version"], capture_output=True, text=True, timeout=10)
        except FileNotFoundError:
            err(f"{a['repo']}: {a['bin']} is not installed")
            continue
        m = re.search(r"\d+\.\d+\.\d+", out.stdout + out.stderr)
        if m and m.group(0) != cap:
            err(f"{a['repo']}: help captured from {cap}, {a['bin']} {m.group(0)} is installed (make help)")


# ---------------------------------------------------------------- 2. config keys

# Where each app's config is parsed. Rust: serde structs; Go: toml tags.
CONFIG_SRC = {
    "roundhouse": ["crates/rh-core/src/config.rs"],
    "switchyard": ["crates/yard-core/src/config.rs", "crates/yard-core/src/manifest.rs"],
    "waybill": ["crates/waybill-core/src/config.rs"],
    "credential-broker": ["internal/board/config.go"],
    "tablet": ["crates/tablet-core/src/config.rs"],
    "logbook": ["crates/logbook-core/src/config.rs"],
    "layover": ["crates/layover-core/src/config.rs"],
    "daypress": ["crates/daypress-core/src/config.rs"],
    "tender": ["crates/tender-core/src/config.rs"],
    "timetable": ["crates/timetable-core/src/config.rs"],
    "tannoy": ["crates/tannoy-core/src/config.rs"],
    "telegraph": ["crates/telegraph-core/src/config.rs"],
    "coupler": ["crates/coupler-core/src/config.rs"],
    "points": ["crates/points-core/src/config.rs"],
    "lineside": ["crates/lineside-core/src/config.rs"],
    "concourse": ["crates/concourse-core/src/config.rs"],
    "freight": ["crates/freight-core/src/config.rs"],
    "gantry": ["crates/gantry-core/src/config.rs"],
    "depot": ["../bar-anchor/src/config.rs"],
}


def rust_keys(src):
    out = []
    for block in re.split(r"\n(?=#\[derive)", src):
        if "Deserialize" not in block.split("\n")[0] or "struct" not in block:
            continue
        m = re.search(r"struct\s+(\w+)\s*\{(.*?)\n\}", block, re.S)
        if not m:
            continue
        rename = None
        for line in m.group(2).split("\n"):
            s = line.strip()
            if s.startswith("//"):
                continue
            r = re.search(r'rename\s*=\s*"([^"]+)"', line)
            if r and s.startswith("#["):
                rename = r.group(1)
                continue
            if "skip_deserializing" in line or re.search(r"#\[serde\([^)]*\bskip\b", line):
                rename = "__skip__"
                continue
            f = re.match(r"\s*(?:pub(?:\([^)]*\))?\s+)?(?:r#)?(\w+)\s*:", line)
            if f:
                if rename != "__skip__":
                    out.append((m.group(1), rename or f.group(1)))
                rename = None
    return out


def go_keys(src):
    return [("board", k) for k in re.findall(r'toml:"([\w-]+)', src)]


def not_config():
    """Structs the audit finds that are not keys a person writes, with why."""
    f = ROOT / "data/not-config.toml"
    return {(r["repo"], r["struct"]) for r in tomllib.loads(f.read_text()).get("skip", [])} if f.exists() else set()


def check_config(apps):
    skip = not_config()
    for a in apps:
        d = SITES / a["repo"]
        keys = []
        for rel in CONFIG_SRC.get(a["repo"], []):
            p = (d / rel).resolve()
            if not p.exists():
                err(f"{a['repo']}: config source {rel} is gone (update CONFIG_SRC)")
                continue
            keys += go_keys(p.read_text()) if p.suffix == ".go" else rust_keys(p.read_text())
        text = (d / "README.md").read_text()
        for p in list(d.glob("packaging/examples/*")) + list(d.glob("docs/*.md")):
            if p.is_file():
                text += p.read_text(errors="replace")
        for struct, k in keys:
            if (a["repo"], struct) in skip:
                continue
            if not re.search(r"(?<![\w-])" + re.escape(k) + r"(?![\w-])", text):
                err(f"{a['repo']}: config key {struct}.{k} is not in its README or examples")


# ---------------------------------------------------------------- 3. links


class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for k in ("href", "src"):
            if a.get(k):
                self.refs.append(a[k])
        if a.get("srcset"):
            self.refs += [s.strip().split(" ")[0] for s in a["srcset"].split(",")]


def check_links():
    pages = {}
    for f in OUT.rglob("*.html"):
        p = Links()
        p.feed(f.read_text())
        pages[f] = p
    for f, p in pages.items():
        for ref in p.refs:
            if re.match(r"^(https?:|mailto:|data:)", ref):
                continue
            path, _, frag = ref.partition("#")
            if not path:
                target = f
            elif path.startswith("/"):
                target = OUT / path.lstrip("/")
            else:
                target = (f.parent / path).resolve()
            if target.is_dir():
                target = target / "index.html"
            rel = f.relative_to(OUT)
            if not target.exists():
                err(f"docs/{rel}: {ref} does not exist")
            elif frag and target.suffix == ".html" and frag not in pages.get(target, Links()).ids:
                err(f"docs/{rel}: no #{frag} in {target.relative_to(OUT)}")


def main():
    apps = tomllib.loads((ROOT / "site.toml").read_text())["app"]
    check_help(apps)
    check_config(apps)
    check_links()
    print(f"{len(errors)} problem(s)" if errors else "ok")
    raise SystemExit(min(len(errors), 100))


if __name__ == "__main__":
    main()
