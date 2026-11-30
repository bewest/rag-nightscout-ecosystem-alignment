#!/usr/bin/env python3
"""Render the complete contributor guide as one living Pages entry."""
from html import escape, unescape
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import urlsplit

import markdown

ROOT = Path(__file__).resolve().parents[2]
TENANCY = "docs/30-design/tenancy"
GUIDE = f"{TENANCY}/how-multitenant-nightscout-works.md"
SOURCES = (GUIDE, f"{TENANCY}/contracts.md", f"{TENANCY}/decisions-in-force.md",
           "tools/site/render_multitenancy.py")
OUTPUT = Path("site/pages/how-multitenant-nightscout-works.html")


def page_href(match):
    target = urlsplit(unescape(match.group(1)))
    if target.scheme or target.netloc or not target.path:
        return match.group(0)
    repo_path = posixpath.normpath(posixpath.join(TENANCY, target.path))
    if repo_path.endswith(".md"):
        doc = Path(repo_path)
        repo_path = str(doc.with_name("index.html") if doc.name == "README.md"
                        else doc.with_suffix(".html"))
    href = posixpath.relpath(repo_path, str(OUTPUT.parent))
    return 'href="' + escape(target._replace(path=href).geturl(), quote=True) + '"'


def render(source, revision):
    title = escape(source.splitlines()[0].removeprefix("# "))
    md = markdown.Markdown(extensions=["tables", "toc"], extension_configs={"toc": {"toc_depth": "2-2"}})
    body = md.convert(source)
    body = re.sub(r'href="([^"]+)"', page_href, body)
    navigation = f'<nav aria-label="On this page"><details><summary>On this page</summary>{md.toc}</details></nav>'
    body = body.replace("<h2 ", navigation + "<h2 ", 1)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{title}</title>
<style>
:root {{ color-scheme: light dark; --rule: #c5d1d3; --tint: #edf4f3; --link: #09566a }}
@media (prefers-color-scheme: dark) {{
  :root {{ --rule: #475e64; --tint: #1a3034; --link: #99d4dd }}
}}
* {{ box-sizing: border-box }}
body {{ font: 1rem/1.6 system-ui, sans-serif; margin: auto; padding: 1.2rem max(1rem, 4vw) 3rem; max-width: 56rem }}
h1,h2,h3 {{ line-height: 1.18; text-wrap: balance }}
h1 {{ font-size: clamp(2rem, 5vw, 3rem); max-width: 24ch }}
h2 {{ margin-top: 2.4rem; border-top: 1px solid var(--rule); padding-top: 1rem }}
h3 {{ margin-top: 1.8rem }} table {{ border-collapse: collapse; width: 100%; overflow-wrap: anywhere }}
th,td {{ text-align: left; vertical-align: top; padding: .55rem; border-bottom: 1px solid var(--rule) }}
th,pre {{ background: var(--tint) }} pre {{ overflow-x: auto; padding: .8rem; line-height: 1.45 }}
code,a {{ overflow-wrap: anywhere }} a,summary {{ color: var(--link) }} a {{ text-underline-offset: .12em }}
summary {{ cursor: pointer; font-weight: 600 }} footer {{ border-top: 1px solid var(--rule); margin-top: 2rem }}
@media print {{ nav {{ display: none }} pre {{ white-space: pre-wrap }} }}
</style></head><body><main>{body}</main><footer>
<p><a href="../../docs/30-design/tenancy/how-multitenant-nightscout-works.html">Guide in the documentation</a>
· Rendered from <code>{escape(revision)}</code></p></footer></body></html>
'''


def main():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--", *SOURCES):
        raise SystemExit("Commit the guide, reference inputs and renderer before rendering.")
    revision = git("log", "-1", "--format=%H", "--", *SOURCES)
    source = (ROOT / GUIDE).read_text(encoding="utf-8")
    (ROOT / OUTPUT).write_text(render(source, revision), encoding="utf-8")
    print(f"Rendered {OUTPUT}\nsource_commit: {revision}")


if __name__ == "__main__":
    main()
