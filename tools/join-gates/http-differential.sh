#!/usr/bin/env bash
# Gate 1. usage: http-differential.sh <candidate core commit> [--control drop-seed] [--reference official/dev] [--out DIR]
#                                     [--single-site]
# Replays conformance/client-corpus (uses with a request shape) against official/dev single site (MongoDB
# 8.0.34, own tmpfs container) and the candidate's multitenant API (PostgreSQL 16.15, Vault; fixture-owned
# containers), or with --single-site the candidate started as the reference is (C7(11) E4). Exit 0 = identical under the comparison, 1 = differences, 2 = the gate itself failed.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../.." && pwd)
cand=$1; shift
ref=official/dev; out=; control=; mode=multitenant; sfx=
while [ $# -gt 0 ]; do case $1 in --reference) ref=$2; shift 2;; --out) out=$2; shift 2;; --control) control=$2; shift 2;; --single-site) mode=single-site; sfx=-single-site; shift;; *) echo "unknown $1" >&2; exit 2;; esac; done
work=${JG_WORK:-/mnt/data/nightscout-workspace/artifacts/join-gates-20261126}
csha=$("$here/prepare-tree.sh" "$cand" "$work/trees/cand-${cand:0:9}" | tail -1)
rsha=$("$here/prepare-tree.sh" "$ref" "$work/trees/ref-${ref//\//-}" | tail -1)
out=${out:-$work/http-differential-${csha:0:9}$sfx${control:+-control-$control}}
python3 -I -c "import yaml,json,sys;json.dump(yaml.safe_load(open(sys.argv[1])),open(sys.argv[2],'w'))" "$repo/conformance/client-corpus/corpus.yaml" "$work/corpus.json"
echo "candidate $csha reference $rsha corpus $(git -C "$repo" log -1 --format=%h -- conformance/client-corpus/corpus.yaml)"
node "$here/http-differential.js" --candidate "$work/trees/cand-${cand:0:9}" --reference "$work/trees/ref-${ref//\//-}" \
  --corpus "$work/corpus.json" --out "$out" --candidate-mode "$mode" ${control:+--control $control}
