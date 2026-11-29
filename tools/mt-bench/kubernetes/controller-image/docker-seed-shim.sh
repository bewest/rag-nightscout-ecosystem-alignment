#!/usr/bin/env bash
# The controller image has no Docker. The deploy binding's secrets.sh makes its role credentials with exactly one
# command, `docker run ... --entrypoint node <app image> /run/ns-overlay/seed.cjs`, offline, with a fresh seed
# directory and the binding's ops overlay mounted. This stands in for that one command and nothing else: it accepts
# only that argument shape and only the pinned application image reference, then runs the same seeder with node
# against the packaged application dependency closure (the image's /opt/app files, see layer.sh).
#   exit 127  not the seeding command (what a missing docker gave before; every other docker command stays absent)
#   exit 66   the image is not the pinned application image
#   exit 64   an argument or environment variable outside the seeding command
set -euo pipefail
app=${NS_SEED_APP:-/opt/seed-app}
refuse() { echo "REFUSED: $1" >&2; exit "$2"; }
[ "${1:-}" = run ] || refuse 'only the seed run is available without Docker' 127
shift
seed= ops= env_args=() image= script= uid=
while [ $# -gt 0 ]; do
  case $1 in
    --rm|--read-only) shift;;
    --network) [ "${2:-}" = none ] || refuse 'network must be none' 64; shift 2;;
    --tmpfs) [ "${2:-}" = /tmp ] || refuse 'unexpected tmpfs' 64; shift 2;;
    --user) uid=${2:-}; shift 2;;
    -w) [ "${2:-}" = /opt/app ] || refuse 'unexpected workdir' 64; shift 2;;
    -v) case ${2:-} in
          *:/seed) seed=${2%:/seed};;
          *:/run/ns-overlay:ro) ops=${2%:/run/ns-overlay:ro};;
          *) refuse 'unexpected mount' 64;;
        esac; shift 2;;
    -e) case ${2:-} in
          NS_EVALUATOR_WORKERS=*|NS_VCPOOL=*) env_args+=("$2");;
          *) refuse 'unexpected environment variable' 64;;
        esac; shift 2;;
    --entrypoint) [ "${2:-}" = node ] || refuse 'unexpected entrypoint' 64; shift 2;;
    -*) refuse "unexpected option $1" 64;;
    *) image=$1; script=${2:-}; [ $# -eq 2 ] || refuse 'unexpected trailing arguments' 64; break;;
  esac
done
[ -n "$image" ] && [ "$script" = /run/ns-overlay/seed.cjs ] || refuse 'not the seeding command' 127
[ -n "$seed" ] && [ -n "$ops" ] || refuse 'seed and overlay mounts are required' 64
[ -f "$app/SEED-PIN.env" ] || refuse 'no packaged application closure' 127
# shellcheck disable=SC1091
. "$app/SEED-PIN.env"
[ "$image" = "$SEED_APP_IMAGE" ] || refuse 'image is not the pinned application image' 66
[ -d "$seed" ] && [ -f "$ops/seed.cjs" ] || refuse 'seed directory or overlay missing' 64
cd "$app"
exec env -i PATH="$PATH" HOME=/tmp TMPDIR=/tmp NODE_ENV=production NS_SOURCE_COMMIT="$SEED_SOURCE_COMMIT" \
  NS_SEED_ROOT="$seed" ${env_args[@]+"${env_args[@]}"} node "$ops/seed.cjs"
