#!/usr/bin/env bash
# display-settings lab: own MongoDB container, synthetic data, Nightscout per combination, screenshots.
#
#   lab.sh [--matrix FILE] [--run-id ID] --tree key=/path/to/cgm-remote-monitor [--tree key=/path ...]
#   lab.sh --serve COMBO_ID [--port N] --tree key=/path   # one live instance; Ctrl-C / SIGTERM tears down
#
# Outputs: $LAB_OUT/<run-id>/ (default LAB_OUT=/mnt/data/nightscout-workspace/artifacts/display-settings-lab).
# NODE_BIN: a Node inside the trees' engines range (default the workspace's Node 24.24.0).
# MONGO_IMAGE: default mongo:7. Everything this script starts is removed on exit.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MATRIX=$HERE/matrix-current.json RUN_ID=$(date -u +%Y%m%dT%H%M%SZ) SERVE= PORT= TREES=()
while [ $# -gt 0 ]; do case $1 in
  --matrix) MATRIX=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); shift 2;;
  --run-id) RUN_ID=$2; shift 2;;
  --serve) SERVE=$2; shift 2;;
  --port) PORT=$2; shift 2;;
  --tree) TREES+=(--tree "$2"); shift 2;;
  *) echo "unknown argument $1" >&2; exit 2;;
esac; done
[ ${#TREES[@]} -gt 0 ] || { echo "need --tree key=/path" >&2; exit 2; }
mountpoint -q /mnt/data || { echo "/mnt/data is not mounted; stop" >&2; exit 2; }
export NODE_BIN=${NODE_BIN:-/mnt/data/nightscout-workspace/tools/node-v24.24.0/bin/node}
[ -x "$NODE_BIN" ] || { echo "NODE_BIN $NODE_BIN not found" >&2; exit 2; }
OUT=${LAB_OUT:-/mnt/data/nightscout-workspace/artifacts/display-settings-lab}/$RUN_ID
[ -n "$SERVE" ] && OUT=$OUT-live-$SERVE
mkdir -p "$OUT"

MPORT=$("$NODE_BIN" -e "const s=require('net').createServer().listen(0,'127.0.0.1',()=>{console.log(s.address().port);s.close()})")
NAME=display-settings-lab-$(echo "$RUN_ID" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9\n' '-')${SERVE:+-live}
LABPID=
cleanup() {
  set +e
  [ -n "$LABPID" ] && kill "$LABPID" 2>/dev/null && wait "$LABPID" 2>/dev/null
  docker rm -f -v "$NAME" >/dev/null 2>&1 && echo "removed container $NAME (and its volumes)"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP

docker run -d --rm --name "$NAME" --ulimit nofile=64000:64000 -p 127.0.0.1:$MPORT:27017 "${MONGO_IMAGE:-mongo:7}" >/dev/null
for i in $(seq 60); do docker exec "$NAME" mongosh --quiet --eval 'db.adminCommand({ping:1}).ok' >/dev/null 2>&1 && break; sleep 1; done
export MONGO_VERSION=$(docker exec "$NAME" mongosh --quiet --eval 'db.version()')
echo "mongo container $NAME on 127.0.0.1:$MPORT, server version $MONGO_VERSION"
URI=mongodb://127.0.0.1:$MPORT/display_settings_lab_test

"$NODE_BIN" "$HERE/lab.js" --mongo "$URI" --out "$OUT" --matrix "$MATRIX" "${TREES[@]}" ${SERVE:+--serve "$SERVE"} ${PORT:+--port "$PORT"} &
LABPID=$!
rc=0; wait "$LABPID" || rc=$?; LABPID=
exit $rc
