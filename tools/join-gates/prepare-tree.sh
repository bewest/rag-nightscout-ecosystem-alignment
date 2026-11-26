#!/usr/bin/env bash
# prepare-tree.sh <commit-or-ref> <dest>: read-only snapshot of a cgm-remote-monitor commit (git archive)
# with node_modules linked from CRM_NODE_MODULES. Never touches another session's worktree files.
# env: CRM_GIT (default: the official checkout's .git in the main alignment checkout; refs official/* live there)
#      CRM_NODE_MODULES (default: the lean-join-probe worktree's)
set -euo pipefail
rev=$1; dest=$2
CRM_GIT=${CRM_GIT:-/home/bewest/src/rag-nightscout-ecosystem-alignment/externals/cgm-remote-monitor-official/.git}
CRM_NODE_MODULES=${CRM_NODE_MODULES:-/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/lean-join-probe-20261126/node_modules}
sha=$(git --git-dir="$CRM_GIT" rev-parse --verify "$rev^{commit}")
rm -rf "$dest"; mkdir -p "$dest"
git --git-dir="$CRM_GIT" archive "$sha" | tar -x -C "$dest"
ln -s "$CRM_NODE_MODULES" "$dest/node_modules"
( cd "$dest" && node -e '
const p=require("./package.json"); const miss=Object.keys(p.dependencies||{}).filter(d=>{try{require.resolve(d+"/package.json")}catch(e){try{require.resolve(d)}catch(e2){return true}}return false});
if(miss.length){console.error("node_modules lacks: "+miss.join(" ")+" (set CRM_NODE_MODULES or npm ci)");process.exit(3)}' )
echo "$sha"
