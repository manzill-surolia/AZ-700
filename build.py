"""Build this exam's study site into _site/<EXAM>/.

    python build.py            build the library, assemble _site/, check links
    python build.py --strict   also fail on any builder warning (CI runs this)

GitHub Pages serves this repo at manzill-surolia.github.io/<EXAM>/, so _site/ stands for the whole host and only
_site/<EXAM>/ is published: the library (src/<exam>/) and 404.html, which sends an earlier or mistyped address on.

The library's builder writes src/<exam>/site/ (index.html, a folder per page (see URLS.md in the CCAF repo), data/,
assets/, and redirect pages at earlier addresses such as task-3b.html and task/3b.html); this script copies that
folder into place, then checks the result: every internal link and #anchor resolves, no link uses pages/, .html
or an old flat address, and no page has an API key baked in.
"""
from __future__ import annotations

import html
import json
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
sys.path.insert(0, str(ROOT / "src"))
from sitekit import flat_slug  # noqa: E402

EXAM = "AZ-700"  # the exam code: this repo's name, and so its folder on the host
SITE = OUT / EXAM  # what is published
LIBRARY = ROOT / "src" / EXAM.lower()
# The homepage, on the same host but in its own repo (Climb-to-be-certified), so its file isn't here to check.
HOMEPAGE = "/Climb-to-be-certified/"
# The ids a builder uses for a baked-in AI key; none may reach the public site.
KEY_IDS = ("az-config", "az700-config")
# Builder report lines that mean something needs fixing.
WARNING = re.compile(r"warning:|Traceback")

# The flat address forms (task-3b, scenario-1, ...): no page lives there now,
# so nothing may link to one.
OLD_ADDRESS = re.compile(
    r"(?:^|\.\./|^/[^/]+/)(?:task-\d+(?:-\d+|[a-z])|scenario-\d+|found-\d+|assessment-\d+|workflow-\d+"
    r"|cheatsheet-\d+)$"
)

HREF = re.compile(r"""\s(?:href|src)=["']([^"']*)["']""")
ID = re.compile(r"""\sid=["']([^"']+)["']""")


def run_builder(strict: bool) -> list[str]:
    args = [sys.executable, "build_site.py", *(["--strict"] if strict else [])]
    res = subprocess.run(args, cwd=LIBRARY, capture_output=True, text=True, encoding="utf-8")
    report = res.stdout + res.stderr
    print(report.rstrip())
    problems = [f"build_site.py exited {res.returncode}"] if res.returncode else []
    if strict:
        problems += [line.strip() for line in report.splitlines() if WARNING.search(line)]
    return problems


def assemble() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(LIBRARY / "site", SITE)


NOT_FOUND = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · Climb to be certified</title><meta name="robots" content="noindex">
<script>
// GitHub Pages serves this page for any address it can't find. Send the reader on when the address
// names a page: a mistyped form (a trailing slash, .html, other letter case) or an old one (task-3-2,
// pages/task-3-2.html, task-3b, task/3b, an out-of-date page name before /skill3c), keeping the #anchor.
(function () {
  var MAP = __MAP__;
  var path = location.pathname;
  var rest = path.replace(/^\/[^\/]*\/*/, "").replace(/\/+$/, "").replace(/\.html$/i, "").replace(/^pages\//i, "").toLowerCase();
  var to = rest === "" || rest === "index" ? "" : MAP[rest];
  // A page name that is out of date: find the page by its last part (skill3c,
  // case-study5, or 3c from the older <name>/d3/3c form).
  if (to === undefined && rest.indexOf("/") > 0) to = MAP["id:" + rest.split("/").pop()];
  if (to === undefined) return;
  var url = "/__EXAM__/" + to;
  if (url !== path) location.replace(url.indexOf("#") < 0 ? url + location.search + location.hash : url);
})();
</script>
<style>
  :root { color-scheme: light dark; --bg: #f6f7fb; --ink: #1c2140; --soft: #545b7a; --accent: #0f766e; }
  @media (prefers-color-scheme: dark) { :root { --bg: #0f1115; --ink: #e8eaed; --soft: #a3adba; --accent: #4fd1c0; } }
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: var(--bg); color: var(--ink);
         font: 17px/1.6 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width: 34rem; padding: 32px 24px; }
  h1 { font-size: 1.8rem; margin: 0 0 8px; }
  p { color: var(--soft); margin: 0 0 20px; }
  ul { list-style: none; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 8px 20px; }
  a { color: var(--accent); font-weight: 600; text-decoration: none; }
  a:hover { text-decoration: underline; }
</style>
</head><body><main>
<h1>Page not found</h1>
<p>This address doesn't match a page. Pick up from one of these:</p>
<ul>
  <li><a href="/Climb-to-be-certified/">Climb to be certified: home</a></li>
  <li><a href="/__EXAM__/">__EXAM__</a></li>
</ul>
</main></body></html>
"""


OLD_TOPIC = re.compile(r"/(?:d\d+|foundations)/([^/]+)$")  # <name>/d3/3c, <name>/foundations/f5


def old_names(p: dict) -> dict[str, str]:
    """A page's earlier names (slug, flat address, aliases, its last part) -> its address."""
    m = {old.lower(): p["href"] for old in (p["slug"], flat_slug(p["slug"]), *p.get("aliases", []))}
    # <page name>/skill3c: found by its last part even if the name part is out of date
    if "/" in p["href"]:
        m["id:" + p["href"].split("/")[-1]] = p["href"]
    for old in p.get("aliases", []):
        topic = OLD_TOPIC.search(old)
        if topic:
            m["id:" + topic.group(1)] = p["href"]
    return m


def write_not_found() -> None:
    """404.html, with every page's current address under its lowercase form and its older names."""
    index = json.loads((SITE / "data" / "index.json").read_text(encoding="utf-8"))
    names: dict[str, str] = {}
    for p in index:
        names |= old_names(p)
        names[p["href"].lower()] = p["href"]
    page = NOT_FOUND.replace("__EXAM__", EXAM).replace("__MAP__", json.dumps(names, separators=(",", ":"), sort_keys=True))
    (SITE / "404.html").write_text(page, encoding="utf-8")


# What marks a redirect page (sitekit.redirect_page): an old address, or a folder that leads to its page.
REDIRECT = '<meta http-equiv="refresh"'


def is_redirect(f: Path) -> bool:
    return f.suffix == ".html" and REDIRECT in f.read_text(encoding="utf-8")


def target_file(base: Path, path: str) -> Path | None:
    """The file a link points at, the way GitHub Pages resolves it."""
    p = (OUT / path.lstrip("/")) if path.startswith("/") else (base.parent / path)
    candidates = [p / "index.html"] if path.endswith("/") or path in ("", ".", "./") else [p, p.with_name(p.name + ".html"), p / "index.html"]
    for c in candidates:
        c = c.resolve()
        if c.is_file() and OUT in c.parents:
            return c
    return None


def check_links() -> list[str]:
    problems: list[str] = []
    ids: dict[Path, set[str]] = {}

    def ids_of(f: Path) -> set[str]:
        if f not in ids:
            ids[f] = {html.unescape(i) for i in ID.findall(f.read_text(encoding="utf-8"))}
        return ids[f]

    pages = sorted(OUT.rglob("*.html"))
    for f in pages:
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(OUT)
        redirect_page = REDIRECT in text
        if any(f'id="{k}"' in text for k in KEY_IDS):
            problems.append(f"{rel}: has a baked-in API key")
        for raw in HREF.findall(text):
            url = html.unescape(raw)
            parts = urlsplit(url)
            if parts.scheme or url.startswith("//"):
                continue  # external (https:, tel:, mailto:, data:)
            if url == HOMEPAGE:
                continue
            path, frag = unquote(parts.path), unquote(parts.fragment)
            if path.endswith(".html") or "/pages/" in f"/{path}" or OLD_ADDRESS.search(posixpath.normpath(path) if path else ""):
                problems.append(f"{rel}: old-style link {url}")
            if path.endswith((".css", ".js")):
                asset = OUT / path.lstrip("/") if path.startswith("/") else (f.parent / path).resolve()
                if not asset.is_file():
                    problems.append(f"{rel}: missing asset {url}")
                continue
            target = f if not path else target_file(f, path)
            if target is None:
                problems.append(f"{rel}: broken link {url}")
            elif target != f and not redirect_page and target.name != "index.html" and is_redirect(target):
                problems.append(f"{rel}: links to a redirect page {url}")
            elif frag and frag not in ids_of(target):
                problems.append(f"{rel}: missing anchor {url}")
    print(f"links: {len(pages)} pages checked, {len(problems)} problems")
    return problems


def main() -> int:
    strict = "--strict" in sys.argv[1:]
    problems = run_builder(strict)
    assemble()
    write_not_found()
    problems += check_links()
    for p in problems[:200]:
        print("problem:", p)
    if len(problems) > 200:
        print(f"... and {len(problems) - 200} more")
    print(f"output: {SITE}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
