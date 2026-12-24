"""Put (or refresh) the docs line under each app README's hero.

    python3 tools/link.py          # write it into every README in site.toml
    python3 tools/link.py --check  # exit 1 listing READMEs without the current line

The line sits between <!-- docs --> markers so build.py can drop it from the
site's own copy of the page.
"""

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITES = Path.home() / "Sites"
BLOCK = re.compile(r"<!-- docs -->.*?<!-- /docs -->\n", re.S)


def line(repo):
    return (
        "<!-- docs -->\n"
        f'<p align="center"><a href="https://lamproom.github.io/{repo}/"><b>Docs</b></a>: '
        "setup, every command and every config key, on one page.</p>\n"
        "<!-- /docs -->\n"
    )


def place(text, repo):
    want = line(repo)
    if BLOCK.search(text):
        return BLOCK.sub(lambda _: want, text, count=1)
    # After the hero paragraph, else after the header banner (Depot has no hero).
    for pat in (r'<p align="center">\s*<img [^>]*hero\.svg[^>]*>\s*</p>\n', r"</picture>\s*</p>\n"):
        m = re.search(pat, text)
        if m:
            return text[: m.end()] + "\n" + want + text[m.end():]
    raise SystemExit(f"error: {repo}: no hero or header to put the docs line under")


def main():
    check = "--check" in sys.argv
    bad = 0
    for a in tomllib.loads((ROOT / "site.toml").read_text())["app"]:
        f = SITES / a["repo"] / "README.md"
        text = f.read_text()
        new = place(text, a["repo"])
        if check:
            if new != text:
                print(f"error: {a['repo']}: README lacks the current docs line (python3 tools/link.py)")
                bad += 1
        elif new != text:
            f.write_text(new)
            print(f"{a['repo']}: docs line written")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
