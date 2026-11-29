#!/usr/bin/env bash
# Layer the seed-without-Docker closure and the current harness commit onto a built campaign controller image.
#
#   layer.sh BASE_CONTROLLER_REF APP_IMAGE_REF TAG
#
# BASE_CONTROLLER_REF  the released controller (the template case, core, deploy, node, kubectl stay as they are)
# APP_IMAGE_REF        the digest-pinned application image the case seeds from; its /opt/app dependency closure
#                      (node_modules, lib, deploy, migrations, package.json) is copied byte for byte to /opt/seed-app
# The harness is the alignment commit at HEAD of this checkout, which must be clean under tools/mt-bench. The shim
# accepts only the pinned APP_IMAGE_REF. Prints the new image id. Pushing is separate.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
base=$1 app=$2 tag=$3
[[ "$app" =~ @sha256:[0-9a-f]{64}$ ]] || { echo "APP_IMAGE_REF must be digest-pinned" >&2; exit 2; }
[ -z "$(git -C "$repo" status --porcelain -- tools/mt-bench)" ] || { echo "tools/mt-bench has uncommitted changes" >&2; exit 2; }
ctx=$(mktemp -d -p "${TMPDIR:-/tmp}"); trap 'docker rm -f "${cid:-none}" >/dev/null 2>&1 || true; rm -rf "$ctx"' EXIT
head=$(git -C "$repo" rev-parse HEAD)
git init -q "$ctx/harness" && git -C "$ctx/harness" fetch -q --depth 1 "file://$repo" "$head" && git -C "$ctx/harness" checkout -q FETCH_HEAD
mkdir -p "$ctx/seed-app"
cid=$(docker create "$app")
for part in node_modules lib deploy migrations package.json package-lock.json; do docker cp -q "$cid:/opt/app/$part" "$ctx/seed-app/$part"; done
commit=$(docker image inspect "$app" --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^NS_SOURCE_COMMIT=//p')
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "application image has no NS_SOURCE_COMMIT" >&2; exit 2; }
printf 'SEED_APP_IMAGE=%s\nSEED_SOURCE_COMMIT=%s\n' "$app" "$commit" > "$ctx/seed-app/SEED-PIN.env"
cp "$here/docker-seed-shim.sh" "$ctx/docker"
cat > "$ctx/Dockerfile" <<DF
FROM $base
USER root
RUN rm -rf /opt/harness
COPY --chown=10001:10001 harness /opt/harness
COPY --chown=root:root seed-app /opt/seed-app
COPY --chown=root:root --chmod=0755 docker /usr/local/bin/docker
RUN chmod -R a-w /opt/seed-app && test "\$(wc -c < /usr/local/bin/docker)" -gt 0
USER 10001
DF
docker build -q -t "$tag" "$ctx"
