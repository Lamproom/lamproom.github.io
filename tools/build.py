# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py==3.0.0", "mdit-py-plugins==0.4.2"]
# ///
"""Build the Lamproom docs site into docs/ from the app repos in ~/Sites.

Each app's page is its README (less the lockup, badges and docs link that
only make sense on GitHub), then its full command reference (the --help
screens captured in data/help by tools/help.py) and every file in its
packaging/examples. Run it with `make build`.
"""

import html
import json
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin

ROOT = Path(__file__).resolve().parent.parent
SITES = Path(os.environ.get("LAMPROOM_SITES", Path.home() / "Sites"))
BRAND = SITES / "lamproom-brand"
OUT = ROOT / "docs"
BASE = "https://lamproom.github.io"
GH = "https://github.com/Lamproom"

# Marks the docs link each README carries under its hero; the page drops it.
DOCS_LINK = re.compile(r"<!-- docs -->.*?<!-- /docs -->\n?", re.S)


def gh_slug(text: str) -> str:
    """GitHub's heading anchors, so a README's own #links keep working."""
    text = re.sub(r"<[^>]+>", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def md() -> MarkdownIt:
    m = MarkdownIt("commonmark", {"html": True, "typographer": False})
    m.enable(["table", "strikethrough"])
    m.use(anchors_plugin, min_level=1, max_level=4, slug_func=gh_slug, permalink=False)
    return m


def load():
    cfg = tomllib.loads((ROOT / "site.toml").read_text())
    catalog = {e["slug"]: e for e in json.loads((BRAND / "catalog.json").read_text())["entries"]}
    versions = json.loads((SITES / "lamproom-pkgbuilds/versions.json").read_text())
    apps = []
    for a in cfg["app"]:
        c = catalog[a["repo"]]
        apps.append({
            **a,
            "name": c["name"],
            "code": c["code"],
            "line": c["socialSub"],
            "what": sentence(c["lockupSub"]),
            "tech": c["tech"],
            "version": versions.get(a["repo"], {}).get("version", ""),
            "dir": SITES / a["repo"],
        })
    return apps


ACRONYMS = {"MPRIS", "GPU", "VPN", "CLI", "SVG", "CPU", "MIT"}


def sentence(caps: str) -> str:
    """BUILD & DEPLOY DISPATCH -> Build & deploy dispatch, keeping acronyms."""
    words = [w if w in ACRONYMS else w.lower() for w in caps.split()]
    words[0] = words[0][:1].upper() + words[0][1:]
    return " ".join(words)


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- README page


def render_md(app, apps, renderer, md: Path, depth: int, queue: set) -> str:
    """Render one of an app's Markdown files for a page `depth` folders below
    docs/. Local images are copied in; links to the app's own docs/*.md
    become subpages (added to `queue`), links to its other files go to GitHub."""
    text = md.read_text()
    text = DOCS_LINK.sub("", text)
    out = renderer.render(text)
    # Top blocks that are GitHub furniture: the lockup and the badge row.
    out = re.sub(
        r'<p align="center">\s*(?:<picture>.*?</picture>|(?:<a [^>]*>)?<img [^>]*img\.shields\.io.*?)\s*</p>\n?',
        "",
        out,
        flags=re.S,
    )
    up = "../" * depth
    repo = app["dir"].resolve()
    by_repo = {a["repo"]: a for a in apps}

    def src(m):
        attr, q, url = m.group(1), m.group(2), m.group(3)
        if re.match(r"^(https?:|data:|#|mailto:)", url):
            return m.group(0)
        path = (md.parent / url).resolve()
        if not path.is_file() or repo not in path.parents:
            return m.group(0)
        rel = path.relative_to(repo).as_posix()
        dest = OUT / app["repo"] / "assets" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        return f"{attr}={q}{up}{app['repo']}/assets/{rel}{q}"

    out = re.sub(r'(src|srcset)=(["\'])([^"\']+)\2', src, out)

    def href(m):
        q, url = m.group(1), m.group(2)
        hit = re.match(rf"^{re.escape(GH)}/([\w.-]+)/?(#.*)?$", url)
        if hit and hit.group(1) in by_repo:
            return f"href={q}{up}{hit.group(1)}/{hit.group(2) or ''}{q}"
        if re.match(r"^(https?:|#|mailto:)", url):
            return m.group(0)
        path_part, _, frag = url.partition("#")
        frag = "#" + frag if frag else ""
        target = (md.parent / path_part).resolve()
        if repo != target and repo not in target.parents:
            return m.group(0)
        rel = target.relative_to(repo).as_posix() if target != repo else ""
        if rel == "README.md":
            return f"href={q}{up}{app['repo']}/{frag}{q}"
        if re.fullmatch(r"docs/[\w.-]+\.md", rel):
            queue.add(rel)
            return f"href={q}{up}{app['repo']}/{Path(rel).stem}/{frag}{q}"
        kind = "tree" if target.is_dir() else "blob"
        return f"href={q}{GH}/{app['repo']}/{kind}/main/{rel}{frag}{q}"

    out = re.sub(r'href=(["\'])([^"\']+)\1', href, out)
    out = out.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    return out


def sub_page(app, apps, renderer, rel: str, queue: set) -> str:
    md = app["dir"] / rel
    body = render_md(app, apps, renderer, md, 2, queue)
    m = re.search(r"^# (.+)$", md.read_text(), re.M)
    title = re.sub(r"[`*_]", "", m.group(1)) if m else Path(rel).stem
    crumb = f'<p class="crumb"><a href="../"><img src="../../marks/{app["repo"]}.svg" alt="" width="22" height="22">{esc(app["name"])}</a> <span aria-hidden="true">/</span> <a href="{GH}/{app["repo"]}/blob/main/{rel}">{esc(rel)}</a></p>'
    main = f'<div class="doc">{crumb}<article>{body}</article></div><aside class="toc" aria-label="On this page"><p>On this page</p>{toc(body)}</aside>'
    return page(f"{title}: {app['name']}: Lamproom docs", f"{app['name']}: {title}", f"{BASE}/{app['repo']}/{Path(rel).stem}/", "../../", nav(apps, app["repo"], "../../"), main)


def help_blocks(app):
    f = ROOT / "data/help" / f"{app['repo']}.json"
    if not f.exists():
        sys.exit(f"error: no captured help for {app['repo']}: run make help")
    return json.loads(f.read_text())["screens"]


def help_html(screen: str) -> str:
    """One --help screen, each command entry its own line group so the
    commands page can filter by entry."""
    rows, cur = [], []
    for line in screen.rstrip().split("\n"):
        starts = re.match(r"^\s{1,4}(?:\S)", line) and not re.match(r"^\s{5,}", line)
        if starts or not line.strip() or not line.startswith(" "):
            if cur:
                rows.append(cur)
            cur = [line]
        else:
            cur.append(line)
    if cur:
        rows.append(cur)
    return "".join(f'<span class="e">{esc(chr(10).join(r))}\n</span>' for r in rows)


def examples(app):
    d = app["dir"] / "packaging/examples"
    files = sorted(p for p in d.glob("*") if p.is_file()) if d.is_dir() else []
    return files


def toc(body: str) -> str:
    items = re.findall(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body)
    lis = []
    for lvl, hid, title in items:
        t = re.sub(r"<[^>]+>", "", title)
        lis.append(f'<li class="l{lvl}"><a href="#{hid}">{t}</a></li>')
    return "<ol>" + "".join(lis) + "</ol>"


def app_page(app, apps, renderer, queue: set) -> str:
    body = render_md(app, apps, renderer, app["dir"] / "README.md", 1, queue)
    screens = help_blocks(app)
    ref = ['<h2 id="command-reference">Command reference</h2>',
           f'<p class="note">Every command, as <code>{esc(app["bin"])} --help</code> prints it in {esc(app["version"])}.</p>']
    for s in screens:
        ref.append(f'<h3 id="help-{gh_slug(s["cmd"])}"><code>{esc(s["cmd"])}</code></h3>' if len(screens) > 1 else "")
        ref.append(f'<pre class="help">{help_html(s["text"])}</pre>')
    ex = examples(app)
    if ex:
        ref.append('<h2 id="example-files">Example files</h2>')
        ref.append(f'<p class="note">Shipped with the package in <code>/usr/share/doc/lamproom-{esc(app["repo"])}-bin/examples</code>, and in the repo under <a href="{GH}/{app["repo"]}/tree/main/packaging/examples">packaging/examples</a>.</p>')
        for p in ex:
            ref.append(f'<h3 id="example-{gh_slug(p.name)}"><code>{esc(p.name)}</code></h3><pre>{esc(p.read_text())}</pre>')
    body += "\n".join(ref)
    head = f"""<header class="apphead">
  <img src="../marks/{app['repo']}.svg" alt="" width="56" height="56">
  <div><h1 id="{app['repo']}">{esc(app['name'])}</h1><p>{esc(app['line'])}</p></div>
  <p class="meta"><span>Version {esc(app['version'])}</span><span><code>paru -S lamproom-{esc(app['repo'])}-bin</code></span><span><a href="{GH}/{app['repo']}">Source on GitHub</a></span></p>
</header>"""
    side = nav(apps, app["repo"], "../")
    main = f'<div class="doc">{head}<article>{body}</article></div><aside class="toc" aria-label="On this page"><p>On this page</p>{toc(body)}</aside>'
    return page(f"{app['name']}: Lamproom docs", app["line"], f"{BASE}/{app['repo']}/", "../", side, main)


# ---------------------------------------------------------------- shared shell


def nav(apps, current, up) -> str:
    groups = [("bar", "The bar"), ("lamp", "Lamps")]
    out = [f'<nav class="side" aria-label="Apps"><a class="home{" on" if current == "" else ""}" href="{up}">Overview</a>',
           f'<a class="home{" on" if current == "commands" else ""}" href="{up}commands/">Every command</a>',
           f'<a class="home{" on" if current == "config" else ""}" href="{up}config/">Every config file</a>']
    for g, label in groups:
        out.append(f"<p>{label}</p>")
        for a in apps:
            if a["group"] != g:
                continue
            on = ' class="on" aria-current="page"' if a["repo"] == current else ""
            out.append(f'<a href="{up}{a["repo"]}/"{on}><img src="{up}marks/{a["repo"]}.svg" alt="" width="22" height="22">{esc(a["name"])}</a>')
    out.append("</nav>")
    return "".join(out)


def page(title, desc, url, up, side, main, extra_head="") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{BASE}/social.png">
<link rel="icon" href="{up}favicon.ico">
<link rel="stylesheet" href="{up}style.css">
{extra_head}</head>
<body>
<a class="skip" href="#main">Skip to the page</a>
<div class="top"><div class="bar">
  <a class="brand" href="{up}"><img src="{up}marks/lamproom.svg" alt="" width="30" height="30"><span>Lamproom</span><small>docs</small></a>
  <a href="{up}commands/">Commands</a><a href="{up}config/">Config</a><a href="{GH}">GitHub</a>
</div></div>
<div class="layout">{side}<main id="main">{main}</main></div>
<footer><p>Lamproom is MIT licensed. Marks, colours and type from <a href="{GH}/brand">Lamproom/brand</a>. The whole bar running together is in <a href="https://github.com/NathanielInman/dotfiles">the dotfiles</a>.</p></footer>
</body>
</html>
"""


# ---------------------------------------------------------------- suite pages


def config_paths(app) -> list[str]:
    text = (app["dir"] / "README.md").read_text() + "\n".join(s["text"] for s in help_blocks(app))
    found = re.findall(r"~/\.config/[\w.\-/]+\.(?:toml|json|jsonc|conf)", text)
    seen = []
    for f in found:
        if f not in seen and "waybar" not in f and "hypr" not in f and "switchyard/tasks.d" not in f:
            seen.append(f)
    return seen[:3]


def config_anchor(app) -> str:
    text = (app["dir"] / "README.md").read_text()
    for h in re.findall(r"^#{2,3} (.+)$", text, re.M):
        if re.match(r"(config|configuration|settings)\b", h, re.I):
            return "#" + gh_slug(h)
    return "#example-files" if examples(app) else "#command-reference"


def home(apps) -> str:
    rows = []
    for a in apps:
        plats = [p.title().replace("Macos", "macOS") for p in a["tech"].split(" · ") if p in ("LINUX", "MACOS", "WINDOWS", "ANDROID")] or ["Linux"]
        rows.append(f"""<a class="row" href="{a['repo']}/" data-q="{esc((a['name'] + ' ' + a['line'] + ' ' + a['what'] + ' ' + a['bin']).lower())}">
  <span class="code">{a['code']}</span><img src="marks/{a['repo']}.svg" alt="" width="36" height="36">
  <span class="nm">{esc(a['name'])}<small>{esc(a['what'])}</small></span>
  <span class="ln">{esc(a['line'])}</span>
  <span class="cmd"><code>{esc(a['bin'])}</code></span><span class="ver">{esc(a['version'])}</span></a>""")
    main = f"""<section class="intro">
  <div><h1>Lamproom docs</h1>
  <p>Every app in the suite puts one lamp in your bar, and a drawer slides out of that icon when you click it. Here is each one's setup, every command and every config key, on one page per app.</p>
  <form class="find" role="search" onsubmit="return false"><label for="q">Find an app</label><input id="q" type="search" placeholder="clipboard, vpn, battery, secrets…" autocomplete="off"></form></div>
  <img class="hero" src="gantry/assets/docs/assets/hero.svg" alt="Gantry, the Lamproom bar, with its lamps and workspaces on a dark Hyprland desktop">
</section>
<section><h2 id="apps">The apps</h2><div class="board" id="board">{''.join(rows)}</div><p class="none" id="none" hidden>Nothing matches. Try <a href="commands/">every command</a>.</p></section>
<section class="two">
  <div><h2 id="install">Install on Arch</h2>
  <p>Add the pkgbuilds repo to the config paru reads (<code>~/.config/paru/paru.conf</code>, or <code>/etc/paru.conf</code>):</p>
  <pre>[lamproom]
Url = https://github.com/Lamproom/pkgbuilds</pre>
  <p>Then take the whole suite or one app. <code>paru -Syu</code> keeps them current.</p>
  <pre>paru -Sy --pkgbuilds          # once: shows you the PKGBUILDs
paru -S lamproom              # every app
paru -S lamproom-tannoy-bin   # or one</pre>
  <p>On macOS, Windows and <code>aarch64</code> Linux, each app's page has its own steps.</p></div>
  <div><h2 id="first-run">After installing</h2>
  <p><code>lamproom setup --apply</code> turns on each app's user service, and <code>lamproom doctor</code> checks them all at once. <a href="gantry/">Gantry</a> is the bar built for these lamps; every app also ships a waybar module if you keep waybar.</p>
  <p>Under them sit <a href="{GH}/bar-anchor">bar-anchor</a>, the library that opens each drawer from the icon you clicked, <a href="{GH}/herokit">Herokit</a>, which draws the demos on these pages, and <a href="{GH}/brand">brand</a>, the marks and colours.</p></div>
</section>
<script>
{{const q=document.getElementById('q'),rows=[...document.querySelectorAll('#board .row')],none=document.getElementById('none');
q.addEventListener('input',()=>{{const v=q.value.trim().toLowerCase();let n=0;for(const r of rows){{const ok=!v||r.dataset.q.includes(v);r.hidden=!ok;n+=ok}}none.hidden=n>0}});}}
</script>"""
    return page("Lamproom docs", "Setup, every command and every config key for the Lamproom bar lamps.", f"{BASE}/", "", nav(apps, "", ""), f'<div class="doc wide">{main}</div>')


def commands(apps) -> str:
    secs = []
    for a in apps:
        blocks = "".join(f'<pre class="help">{help_html(s["text"])}</pre>' for s in help_blocks(a))
        secs.append(f'<section class="cmds" id="{a["repo"]}"><h2><img src="../marks/{a["repo"]}.svg" alt="" width="28" height="28"><a href="../{a["repo"]}/#command-reference">{esc(a["name"])}</a> <code>{esc(a["bin"])}</code></h2>{blocks}</section>')
    main = f"""<h1>Every command</h1>
<p>Each app's <code>--help</code>, as its current release prints it. Type to keep only the commands that match.</p>
<form class="find" role="search" onsubmit="return false"><label for="q">Filter commands</label><input id="q" type="search" placeholder="doctor, toggle, --json…" autocomplete="off"></form>
{''.join(secs)}
<script>
{{const q=document.getElementById('q'),secs=[...document.querySelectorAll('.cmds')];
q.addEventListener('input',()=>{{const v=q.value.trim().toLowerCase();for(const s of secs){{let n=0;for(const e of s.querySelectorAll('.e')){{const ok=!v||e.textContent.toLowerCase().includes(v);e.hidden=!ok;n+=ok}}s.hidden=v&&!n}}}});}}
</script>"""
    return page("Every command: Lamproom docs", "The --help of every Lamproom app on one page.", f"{BASE}/commands/", "../", nav(apps, "commands", "../"), f'<div class="doc wide">{main}</div>')


def config_page(apps) -> str:
    rows = []
    for a in apps:
        paths = "<br>".join(f"<code>{esc(p)}</code>" for p in config_paths(a)) or "none"
        rows.append(f'<tr><td class="name"><a href="../{a["repo"]}/{config_anchor(a)}"><img src="../marks/{a["repo"]}.svg" alt="" width="22" height="22">{esc(a["name"])}</a></td><td>{paths}</td><td><a href="../{a["repo"]}/{config_anchor(a)}">Every key</a></td></tr>')
    main = f"""<h1>Every config file</h1>
<p>Each app reads one TOML file and runs on defaults without it. Change a key and the app picks it up on its own, or after <code>&lt;app&gt; restart</code> where its page says so. <code>lamproom theme</code> sets the palette for all of them at once.</p>
<div class="scroll"><table><thead><tr><th>App</th><th>File</th><th>Keys</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""
    return page("Every config file: Lamproom docs", "Where each Lamproom app keeps its config, and a link to every key.", f"{BASE}/config/", "../", nav(apps, "config", "../"), f'<div class="doc wide">{main}</div>')


# ---------------------------------------------------------------- main


def main():
    apps = load()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "marks").mkdir(parents=True)
    (OUT / "fonts").mkdir()
    for a in apps + [{"repo": "lamproom"}]:
        shutil.copyfile(BRAND / "marks" / a["repo"] / "mark.svg", OUT / "marks" / f"{a['repo']}.svg")
    for f in (BRAND / "fonts").glob("*"):
        shutil.copyfile(f, OUT / "fonts" / f.name)
    shutil.copyfile(BRAND / "marks/lamproom/favicon.ico", OUT / "favicon.ico")
    shutil.copyfile(BRAND / "social/lamproom.png", OUT / "social.png")
    shutil.copyfile(ROOT / "static/style.css", OUT / "style.css")
    (OUT / ".nojekyll").write_text("")
    renderer = md()
    for a in apps:
        (OUT / a["repo"]).mkdir(exist_ok=True)
        queue, done = set(), set()
        (OUT / a["repo"] / "index.html").write_text(app_page(a, apps, renderer, queue))
        while queue - done:
            rel = sorted(queue - done)[0]
            done.add(rel)
            d = OUT / a["repo"] / Path(rel).stem
            d.mkdir(exist_ok=True)
            (d / "index.html").write_text(sub_page(a, apps, renderer, rel, queue))
    (OUT / "index.html").write_text(home(apps))
    for name, fn in (("commands", commands), ("config", config_page)):
        (OUT / name).mkdir()
        (OUT / name / "index.html").write_text(fn(apps))
    (OUT / "404.html").write_text(page("Not here: Lamproom docs", "Page not found.", f"{BASE}/404.html", "/", nav(apps, "-", "/"),
        '<div class="doc wide"><h1>Not here</h1><p>That page moved or never was. <a href="/">Start from the overview</a>.</p></div>'))
    print(f"built {len(apps)} app pages into {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
