#!/usr/bin/env bash
# Gate 3: the matched 1k read-latency comparison, arm A = ea2ea0a52 (current layout, published 5k image),
# arm B = the join head (a parameter), deploy pins from J6 (aea80557 = 071ac025d + inventory and bootstrap grants).
# The harness is tools/mt-bench/kubernetes/p95_matched (prepare.py, execute.py, score.py); nothing here
# touches a cluster except `run`, which needs the lane C release record.
#   p95-matched.sh render <join-core-commit> [--image REF]   offline: render both arms, fit vs allocatable, controls
#   p95-matched.sh build-image <join-core-commit>            build and push arm B's image (registry push), re-render with its digest
#   p95-matched.sh run <join-core-commit> <release-record>   arm A, then arm B, then the scorer (cluster)
# env: JOIN_DEPLOY (default aea80557aac7f0620026c621106eb7f8502319c7), CRM_REPO (core repo for the overlay worktree),
#      P95_OUT (default artifacts/join-gates-20261126/p95-<core9>)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../.." && pwd)
H=$repo/tools/mt-bench/kubernetes/p95_matched
cmd=$1; core=$2; shift 2
JOIN_DEPLOY=${JOIN_DEPLOY:-aea80557aac7f0620026c621106eb7f8502319c7}
CRM_REPO=${CRM_REPO:-/home/bewest/src/rag-nightscout-ecosystem-alignment/externals/cgm-remote-monitor-official}
DEPLOY_GIT=${P95_DEPLOY_REPO:-/mnt/data/nightscout-workspace/worktrees/deploy/p95-1k-matched-20261126}
export P95_DEPLOY_REPO=$DEPLOY_GIT
OUT=${P95_OUT:-/mnt/data/nightscout-workspace/artifacts/join-gates-20261126/p95-${core:0:9}}
core=$(git -C "$CRM_REPO" rev-parse --verify "$core^{commit}")
# the deploy pin must carry the storage-key namespace: ancestor-or-equal of nothing weaker than 071ac025d
git -C "$DEPLOY_GIT" merge-base --is-ancestor 071ac025d57e89e4087db2f3fe4fca1754fd95ca "$JOIN_DEPLOY" || { echo "deploy $JOIN_DEPLOY does not carry 071ac025d (storage keys)" >&2; exit 2; }
mkdir -p "$OUT"
case $cmd in
  render)
    image=; [ "${1:-}" = --image ] && image=$2
    python3 -B "$H/prepare.py" --out "$OUT" ${P95_NODES_JSON:+--nodes-json "$P95_NODES_JSON"} --arm-b-core "$core" --arm-b-deploy "$JOIN_DEPLOY" ${image:+--arm-b-image "$image"} | tee "$OUT/render.log" ;;
  build-image)
    : "${CRM_REPO:?}"
    DEPLOY_WT=/mnt/data/nightscout-workspace/worktrees/deploy/join-gates-${JOIN_DEPLOY:0:9}
    [ -e "$DEPLOY_WT" ] || git -C "$DEPLOY_GIT" worktree add --detach "$DEPLOY_WT" "$JOIN_DEPLOY"
    [ "$(git -C "$DEPLOY_WT" rev-parse HEAD)" = "$JOIN_DEPLOY" ]
    TARGET=/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/p95m-arm-b-${core:0:12}
    [ -e "$TARGET" ] || "$DEPLOY_WT/tools/compose-overlay.sh" "$CRM_REPO" "$TARGET" "$core"
    TAG=nightscout-mt-qualification:p95m-${core:0:12}-${JOIN_DEPLOY:0:9}
    (cd "$TARGET" && node deploy/multitenant/build.js --image "$TAG") 2>&1 | tee "$OUT/arm-b-image-build.log"
    REPO=registry.digitalocean.com/staget1pal0/nightscout-mt-qualification
    docker tag "$TAG" "$REPO:${TAG#*:}"
    docker push "$REPO:${TAG#*:}" | tee "$OUT/arm-b-image-push.log"
    DIGEST=$(grep -o 'digest: sha256:[a-f0-9]\{64\}' "$OUT/arm-b-image-push.log" | head -1 | cut -d' ' -f2)
    python3 - "$(docker image inspect --format '{{json .Config.Labels}}' "$TAG")" "$core" "$JOIN_DEPLOY" "$REPO@$DIGEST" "$OUT/arm-b-image.json" <<'PY'
import json, sys
labels, core, deploy, ref, out = json.loads(sys.argv[1]), *sys.argv[2:]
assert labels['org.opencontainers.image.revision'] == core and labels['org.nightscout.deploy.revision'] == deploy, labels
json.dump({'reference': ref, 'core': core, 'deploy': deploy}, open(out, 'w'), indent=2)
PY
    "$0" render "$core" --image "$(python3 -c "import json;print(json.load(open('$OUT/arm-b-image.json'))['reference'])")" ;;
  run)
    release=${1:?lane C worker release record}
    python3 -c "import json,sys; sys.exit(0 if json.load(open('$OUT/arm-b/fit.json'))['ready'] else 'arm B image not built: run build-image first')"
    cd "$H"
    python3 -B execute.py arm-a --out "$OUT" --release "$release" 2>&1 | tee -a "$OUT/arm-a.log"
    python3 -B execute.py arm-b --out "$OUT" --release "$release" 2>&1 | tee -a "$OUT/arm-b.log"
    python3 -B score.py --out "$OUT" | tee "$OUT/score.txt" ;;
  *) echo "usage: $0 render|build-image|run <join-core> ..." >&2; exit 2 ;;
esac
