#!/usr/bin/env python3
"""Count cgm-remote-monitor's tests per tier, for the "How we test Nightscout" page.

  tools/site/measure_tests.py <checkout with node_modules> --ref <commit>

Lists the tests with mocha --dry-run; no test body runs and no database is used.
The checkout's lib/ and tests/ must equal <commit>'s. Rewrites the `tests` block of
docs/00-overview/how-we-test-nightscout-data.json; re-render the page afterwards.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "docs/00-overview/how-we-test-nightscout-data.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--ref", required=True)
    args = parser.parse_args()
    root = args.checkout.resolve()

    def run(*cmd, **kw):
        return subprocess.run(cmd, cwd=root, capture_output=True, text=True, **kw)

    if run("git", "diff", "--quiet", args.ref, "--", "lib", "tests", "package.json").returncode:
        sys.exit(f"{root}: lib/, tests/ or package.json differ from {args.ref}")
    commit = run("git", "rev-parse", "--short=9", args.ref).stdout.strip()
    tiers = list(json.loads((root / "tests/tiers.json").read_text())["tiers"])

    # The variables of tests/ci.test.env, with a database address nothing answers on.
    env = "\n".join(
        "CUSTOMCONNSTR_mongo=mongodb://127.0.0.1:9/testdb" if line.startswith("CUSTOMCONNSTR_mongo=") else line
        for line in (root / "tests/ci.test.env").read_text().splitlines())

    def count(tier):
        files = sorted(set(re.findall(r"tests/\S+\.test\.js", run("node", "scripts/test-tiers.js", "list", tier).stdout)))
        hooks = "./tests/browser/hooks.js" if tier == "browser" else "./tests/hooks.js"
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as handle:
            handle.write(env + "\n")
        try:
            out = run("node", "bin/with-env.js", handle.name, "node_modules/mocha/bin/mocha.js", "--dry-run",
                      "--reporter", "dot", "--require", hooks, "--exit", *files, timeout=180)
        finally:
            os.unlink(handle.name)
        found = {word: int(n) for n, word in re.findall(r"^ +(\d+) (passing|pending|failing)", out.stdout, re.M)}
        if out.returncode or "passing" not in found or found.get("failing"):
            sys.exit(f"{tier}: could not list the tests\n{out.stdout[-800:]}{out.stderr[-800:]}")
        return {"tier": tier, "files": len(files), "run": found["passing"], "skipped": found.get("pending", 0)}

    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(count, tiers))
    data = json.loads(DATA.read_text(encoding="utf-8"))
    data["tests"] = {"commit": commit, "measured": datetime.date.today().isoformat(), "tiers": rows}
    DATA.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(commit, sum(r["files"] for r in rows), "files,", sum(r["run"] + r["skipped"] for r in rows), "tests")


if __name__ == "__main__":
    main()
