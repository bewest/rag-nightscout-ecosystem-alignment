#!/usr/bin/env bash
# BFQ-262 gate: run the BF-262 tests (tests/serve-ui.test.js -g "BF-262") on a git archive of <code-ref>.
# Usage: bfq262-serve-ui.sh <code-ref> [<test-ref>]
#   <test-ref>: overlay tests/serve-ui.test.js from this ref (the control runs the fix's test on the base code).
# Reads the official checkout with git archive into an own scratch tree and runs `npm ci` there (never a borrowed
# node_modules). Mongo points at a dead port; these tests never open a database. The scratch tree is reused
# between runs (marker file) because npm ci builds the client bundle; delete it to rebuild.
set -euo pipefail
code_ref=${1:?code ref}; test_ref=${2:-}
here=$(cd "$(dirname "$0")/../../.." && pwd)
crm=${QUEUE_GATE_ROOT:-$here}/externals/cgm-remote-monitor-official
root=${BFQ262_SCRATCH:-/mnt/data/nightscout-workspace/scratch/bfq262-gate}
full=$(git -C "$crm" rev-parse --verify "$code_ref^{commit}")
dir=$root/$full
if [ ! -e "$dir/.ready" ]; then
  rm -rf "$dir"; mkdir -p "$dir"
  git -C "$crm" archive "$full" | tar -x -C "$dir"
  (cd "$dir" && npm ci >"$dir/npm-ci.log" 2>&1) || { echo "npm ci failed, see $dir/npm-ci.log" >&2; exit 2; }
  touch "$dir/.ready"
fi
git -C "$crm" show "${test_ref:-$full}:tests/serve-ui.test.js" >"$dir/tests/serve-ui.test.js"
cd "$dir"
NODE_ENV=test CUSTOMCONNSTR_mongo=mongodb://127.0.0.1:1/dead API_SECRET=abcdefghij123 HOSTNAME=localhost INSECURE_USE_HTTP=true \
  npx mocha tests/serve-ui.test.js -g "BF-262" --fail-zero --timeout 5000 --exit
