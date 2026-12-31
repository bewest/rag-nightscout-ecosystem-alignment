#!/usr/bin/env python3
"""Render "How we test Nightscout" (living page).

The app grid is read from conformance/client-corpus/corpus.yaml and the difference
classes from the 16.0.0 colophon data, so neither is copied. Test counts come from
tools/site/measure_tests.py. All are named as sources in site/pages/pages.yaml.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import markdown
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_cgm1600_colophon as base
from render_cgm1600_colophon import BASE_CSS, REPO, VIZ_CSS, esc, git

SRC = base.SRC = "docs/00-overview/HOW-WE-TEST-NIGHTSCOUT.md"
DATA = "docs/00-overview/how-we-test-nightscout-data.json"
CORPUS = "conformance/client-corpus/corpus.yaml"
COLOPHON_DATA = "releases/cgm-remote-monitor-16.0.0/colophon-data.json"
OUT = REPO / "site/pages/how-we-test-nightscout.html"

COLUMNS = [("entries", "Glucose"), ("treatments", "Insulin, carbs"), ("devicestatus", "Device"),
           ("profile", "Profile"), ("other", "Other")]
READS, WRITES = {"read", "history"}, {"write", "edit", "delete"}
LEVELS = [("late", "A"), ("mid", "B"), ("read", "C"), ("own", "–")]
CSS = """
.flow{list-style:none;counter-reset:s;padding:0;margin:20px 0 24px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.flow li{counter-increment:s;border:1px solid var(--rule);border-top:3px solid var(--accent);border-radius:6px;background:var(--surface);padding:10px 12px;font-size:14px;line-height:1.45}
.flow li:before{content:counter(s);color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.flow strong{display:block;font-size:15px;line-height:1.3;margin:2px 0 4px}
.apps th,.apps td{padding:6px 10px}.apps tbody th{background:none;text-transform:none;letter-spacing:0;font-size:14px;color:var(--ink);font-weight:600;white-space:nowrap}
.apps td{border-left:1px solid var(--rule);font-size:13px;white-space:nowrap;text-align:center}.apps thead th+th{text-align:center}.apps .rw{background:var(--accent);color:var(--surface)}.apps .w{background:color-mix(in srgb,var(--accent) 45%,var(--surface));color:var(--ink)}
.apps .r{background:color-mix(in srgb,var(--accent) 16%,var(--surface));color:var(--ink)}.apps .lv{text-align:center}
.apps .none{color:var(--muted)}
.bars{border-collapse:collapse;width:100%;margin:12px 0 4px}.bars th,.bars td{border:0;padding:4px 0;font-size:14px;vertical-align:middle}
.bars th{background:none;text-transform:none;letter-spacing:0;font-weight:400;color:var(--ink);width:38%;padding-right:12px;text-align:right}
.bars td>div{display:flex;align-items:center;gap:8px}.bars i{display:block;height:18px;min-width:2px;border-radius:0 4px 4px 0;background:var(--accent);flex:none}
@media (max-width:900px){.flow{grid-template-columns:1fr}}
@media (max-width:560px){.kpis{grid-template-columns:1fr}.viz{padding:12px 8px}.apps th,.apps td{padding:5px 3px}.apps thead th{font-size:10px;letter-spacing:0;text-transform:none}.apps tbody th{white-space:normal;font-size:11.5px}.apps td{font-size:12px}}
"""


def figure(title, note, body):
    return (f'<figure class="viz"><figcaption><strong>{esc(title)}</strong><span>{esc(note)}</span></figcaption>'
            f"{body}</figure>")


def bars(title, note, rows, value):
    """Horizontal bars as a table: the numbers are text, and it stays readable on a phone."""
    top = max(row[value] for row in rows) or 1
    body = "".join(
        f'<tr title="{esc(row["label"])}: {row[value]:,}"><th scope="row">{esc(row["label"])}</th><td><div>'
        f'<i style="width:{74 * row[value] / top:.2f}%{";visibility:hidden;width:0;min-width:0" if not row[value] else ""}"></i>'
        f"{row[value]:,}</div></td></tr>" for row in rows)
    return figure(title, note, f'<table class="bars"><tbody>{body}</tbody></table>')


def kpis(data, corpus, classes):
    tests = data["tests"]
    rows = tests["tiers"]
    total = sum(r["run"] + r["skipped"] for r in rows)
    apps = [c for c in corpus["clients"] if data["replay"][c["id"]] != "own"]
    cells = [
        ("Automated tests written", f"{total:,}", f"in {sum(r['files'] for r in rows):,} files; they run in several groups"),
        ("Open-source projects read", f"{len(apps)}", f"{sum(u['client'] != 'cgm-remote-monitor' for u in corpus['uses'])} kinds of request, each with its source line"),
        ("Invented uploads and edits compared with 15.0.9", "4,910", f"{sum(c['count'] for c in classes['classes']):,} came out differently, sorted into groups with a written reason"),
    ]
    return '<div class="kpis">' + "".join(
        f'<div class="kpi"><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div><div class="d">{esc(d)}</div></div>'
        for k, v, d in cells) + "</div>"


def flow():
    steps = [
        ("Read the app", "What does it send, and what does it need back? We note the line of source."),
        ("Try it", "We send the same request to the published version and the new one."),
        ("Decide", "Is a difference meant, or a fault? The decision is written down."),
        ("Write the test", "It should fail without the change and pass with it."),
        ("Keep running it", "It runs on every later change, for as long as the behaviour stands."),
    ]
    return '<ol class="flow">' + "".join(f"<li><strong>{esc(a)}</strong>{esc(b)}</li>" for a, b in steps) + "</ol>"


def tiers(data):
    rows = sorted(({"label": data["tier_labels"][r["tier"]], "tests": r["run"] + r["skipped"], **r}
                   for r in data["tests"]["tiers"]), key=lambda r: -r["tests"])
    skipped = next(r["skipped"] for r in rows if r["tier"] == "integration")
    return bars("Automated tests by layer",
                     f"Counted on {data['tests']['measured']} at {data['tests']['commit']}. {skipped:,} of the integration "
                     "tests need PostgreSQL or Vault, and run separately.", rows, "tests")


def cell(uses):
    ops = {o for u in uses for o in u["operations"]}
    r, w = bool(ops & READS), bool(ops & WRITES)
    if not (r or w):
        return "none", ""
    return ("rw", "R W") if r and w else ("w", "W") if w else ("r", "R")


def grid(data, corpus):
    known = {key for key, _ in COLUMNS}
    levels = dict(LEVELS)
    order = [key for key, _ in LEVELS]
    apps = []
    for client in corpus["clients"]:
        uses = [u for u in corpus["uses"] if u["client"] == client["id"]]
        level = data["replay"].get(client["id"])
        if level not in levels:
            sys.exit(f"render: no replay level for corpus client {client['id']}; add it to {DATA}")
        apps.append((order.index(level), -len(uses), client, uses, level))
    if extra := set(data["replay"]) - {c["id"] for c in corpus["clients"]}:
        sys.exit(f"render: replay levels for clients not in the corpus: {sorted(extra)}")
    body = ""
    for _, _, client, uses, level in sorted(apps, key=lambda a: a[:2]):
        name = re.sub(r" \((?:own client.*|report chain.*|Nightscout write-back.*)\)", "", client["name"])
        if client["id"] == "cgm-remote-monitor":
            name = "Nightscout's own website"
        tds = ""
        for key, _ in COLUMNS:
            css, text = cell([u for u in uses if (u["collection"] if u["collection"] in known else "other") == key])
            tds += f'<td class="{css}">{text}</td>'
        body += (f'<tr><th scope="row">{esc(name)}</th><td class="lv" title="{esc(data["replay_levels"][level])}">'
                 f'<span role="img" aria-label="{esc(data["replay_levels"][level])}">{levels[level]}</span></td>{tds}</tr>')
    head = "".join(f"<th>{esc(label)}</th>" for _, label in COLUMNS)
    legend = "".join(f"<li><b>{mark}</b> {esc(data['replay_levels'][key])}</li>" for key, mark in LEVELS)
    return figure("What each project reads and writes, and what we tried",
                  "R: the project reads this from Nightscout. W: it writes it. Blank: none in our list. \"Other\" is food, activity, settings, or requests for "
                  "any kind of data.",
                  f'<ul class="viz-legend">{legend}</ul><div class="tw apps"><table><thead><tr><th>Project</th><th>Tried</th>{head}'
                  f"</tr></thead><tbody>{body}</tbody></table></div>")


def classes_chart(classes):
    names = {"(a)": "Changed on purpose", "(b)": "Now refused on purpose", "(c)": "Odd behaviour kept", "(d)": "Old fault gone",
             "(e)": "Remaining fault found", "(f)": "New fault found"}
    rows = [{"label": names[c["label"][:3]], "test_cases": c["count"]} for c in classes["classes"]]
    total = sum(r["test_cases"] for r in rows)
    return bars(f"One comparison: {total:,} differences between 15.0.9 and 16.0.0, sorted",
                "4,910 invented uploads and edits, compared on 2026-12-18 with that day's build of 16.0.0 (8921ebaa2). One "
                "setting, a unique index on identifiers, was off so that duplicates could be tried. Later changes are not in "
                "this chart.", rows, "test_cases")


def main():
    data = json.loads((REPO / DATA).read_text(encoding="utf-8"))
    corpus = yaml.safe_load((REPO / CORPUS).read_text(encoding="utf-8"))
    classes = json.loads((REPO / COLOPHON_DATA).read_text(encoding="utf-8"))["rerun_8921"]
    if "2,805 differing cells" not in classes["title"] or "8921ebaa2" not in classes["title"]:
        sys.exit("render: the colophon's difference run changed; update the chart text in classes_chart")
    charts = {
        "kpis": kpis(data, corpus, classes), "flow": flow(), "tiers": tiers(data), "grid": grid(data, corpus),
        "classes": classes_chart(classes),
        "growth": bars("Tests passing in one full run",
                            "Everything that npm test runs. It leaves out browser tests, and tests that need PostgreSQL "
                            "or Vault, so these numbers are lower than the total above. " + data["growth"]["trees"], data["growth"]["runs"], "passing"),
    }
    commit = git("log", "-1", "--format=%h", "--", SRC, DATA, CORPUS, COLOPHON_DATA) or "uncommitted"
    date = git("log", "-1", "--format=%cs", "--", SRC, DATA, CORPUS, COLOPHON_DATA) or "not yet committed"
    title, _, body = (REPO / SRC).read_text(encoding="utf-8").partition("\n")
    title = title.removeprefix("# ").strip()
    markers = re.findall(r"<!-- chart: ([\w-]+) -->", body)
    if sorted(markers) != sorted(charts):
        sys.exit(f"render: chart markers {sorted(markers)} do not match {sorted(charts)}")
    body = re.sub(r"<!-- chart: ([\w-]+) -->", r"\n\nCHART_\1\n\n", body)
    md = markdown.Markdown(extensions=["tables", "toc"], extension_configs={"toc": {"toc_depth": "2"}})
    content = md.convert(body)
    content = re.sub(r'href="([^"]+)"', lambda m: 'href="%s"' % esc(base.site_href(html.unescape(m.group(1)))), content)
    content = content.replace("<table>", '<div class="tw"><table>').replace("</table>", "</table></div>")
    meta, _, content = content.partition("</p>")
    for key, fragment in charts.items():
        content = content.replace(f"<p>CHART_{key}</p>", fragment)
    toc = "".join(f'<li><a href="#{esc(t["id"])}">{esc(t["name"])}</a></li>' for t in md.toc_tokens)
    OUT.write_text(f"""<!doctype html>
<!-- Generated by tools/site/render_how_we_test.py from {SRC} and its data at {commit}. -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{BASE_CSS}{VIZ_CSS}{CSS}</style></head><body><div class="wrap"><header class="top"><h1>{esc(title)}</h1><div class="meta">{meta}</p></div>
<p class="src">Living document, drawn from <a href="{esc(base.site_href('HOW-WE-TEST-NIGHTSCOUT.md'))}">its source text</a>, <a href="{esc(base.site_href('../../conformance/client-corpus/README.md'))}">the client corpus</a> and recorded test runs. Last changed {esc(date)} at <code>{esc(commit)}</code>.</p></header>
<div class="grid"><nav class="toc" aria-label="Sections"><div class="cap">On this page</div><ol>{toc}</ol></nav><main class="doc">{content}</main></div></div></body></html>
""", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)} at {commit} ({date})")


if __name__ == "__main__":
    main()
