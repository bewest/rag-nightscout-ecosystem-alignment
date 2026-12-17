# PG-SCALE phase 2B runbook (paid, executed literally)

*Contributor-facing. Written by phase 2A (2026-12-03). Execute each step exactly as written, in order. **Any step whose
command fails, is refused, or prints something other than what the step says to expect: stop, do not improvise, tear
down (step 12) if anything paid exists, and report.** A refused command stops that step; never re-express it.*

Approval: maintainer go for step 2 (local brief `BRIEF-PG-SCALE-20261203.md`): one `g-16vcpu-64gb` PostgreSQL node plus
one `g-16vcpu-64gb` load node, 10k fixture, points 5k, 10k (35 min), 10k x1.5. **Lane ceiling $6.** Pushing lab images
to the private DigitalOcean registry is routine. Never 127.0.0.1:27017. Workstation work on cores 6-7 only
(`taskset -c 6,7`, `--cpuset-cpus 6-7`); check first that no other lane's container is pinned there
(`for c in $(docker ps -q); do echo "$(docker inspect -f '{{.Name}} {{.HostConfig.CpusetCpus}}' $c)"; done | grep -E ' .*[67]'`
must print nothing), otherwise stop and report.

## Fixed values

```bash
export LANE=pgscale-20261203
export BR=/mnt/data/nightscout-workspace/worktrees/alignment/pg-scale-2a-20261203     # branch claude/pg-scale-2a-20261203
export T=$BR/tools/mt-bench/pg-replay
export RUN=/mnt/data/nightscout-workspace/artifacts/pg-scale-2b-20261203            # new; raw outputs, never in Git
export A2=/mnt/data/nightscout-workspace/artifacts/pg-scale-2a-20261203             # 2A outputs (templates.json)
# NS_QUAL_REGISTRY (registry host and namespace) is set in the operator's environment, outside Git; see kubernetes/README.md
export REG=${NS_QUAL_REGISTRY}/nightscout-mt-qualification
export APP=$REG@sha256:60798e78687fb068025c81b5afb76ebb303dce69b33f01f2b21a7c6a96ce1790     # run d app (core 366fc1b83)
export TOOL=$REG@sha256:bea71471bb1c9f5d65b5de0b560945907ccaa378294c4a2660222cc8dc1b676d    # run d fixture tool (366fc1b83, harness 7658315157)
export PGIMG=${NS_QUAL_REGISTRY}/multienv@sha256:99bf5f7dead9dabe90c139e6260e69f41ecaf63985af8c2b088a236ce90cdd15  # run d PostgreSQL 16.16
export CTX=do-sfo2-do-helloworld CLUSTER=do-helloworld
export K="kubectl --context $CTX"
```

## 0. Confirm (no spend)

```bash
git -C $BR rev-parse HEAD                      # expect the head named in the handoff's 2A section
sha256sum $A2/templates.json   # expect 20850797c3777d6f4e845e3851da6b1e7df81035669c5217a68aecdb3003f5c9
python3 -c "import json;t=json.load(open('$A2/templates.json'));print(len(t['kinds']), len(t['labels']))"   # expect: 64 16
doctl kubernetes cluster node-pool list $CLUSTER --format Name   # expect no pgs-pg and no pgs-load
$K get ns pgscale 2>&1 | grep -q NotFound && echo ns-absent        # expect ns-absent
doctl compute volume list --format Name,Size | grep -c pvc- ; doctl compute snapshot list --resource volume --format Name | wc -l
df -h / /mnt/data                                # / needs 20 GB free, /mnt/data 15 GB
mkdir $RUN && chmod 700 $RUN && cd $RUN
```
Write the pool/volume/snapshot counts into `$RUN/baseline.txt` (teardown compares against it).

## 1. Build the 10k fixture (workstation, cores 6-7, no spend; about 85 min, read-derived from 3k's 3,820 s x 1.33)

```bash
python3 - <<'EOF'
import json,time
s=json.load(open('/mnt/data/nightscout-workspace/worktrees/alignment/pg-scale-2a-20261203/tools/mt-bench/pg-replay/fixture10k/spec-10k.template.json'))
s['anchorUnixMs']=int(time.time()*1000)//300000*300000
json.dump(s,open('/mnt/data/nightscout-workspace/artifacts/pg-scale-2b-20261203/spec-10k.json','w'))
EOF
echo '{"core":"366fc1b832b220b81aba9be2be0a24a205fe6053","deploy":"bc728f0150b88e45eb643516cc95a2dc6e61faa5","harness":"76583151574b335c64b9d56c140c1fd48ac84e4b"}' > $RUN/source.json
mkdir $RUN/scratch
export FIXTURE_SETS="$(cat $T/fixture10k/sets-10k.json)" FIXTURE_CATALOGUE="$(cat $T/fixture10k/catalogue-round6.json)" \
  FIXTURE_CONTAINER_NAME=pgs-10k-build FIXTURE_SCRATCH=$RUN/scratch FIXTURE_DOCKER_ARGS="--cpuset-cpus 6-7" \
  FIXTURE_IMAGE=$REG:pgscale-fixture10k-366fc1b83
( sleep 8; docker update --cpuset-cpus 6-7 pgs-10k-build >/dev/null ) &
time taskset -c 6,7 $BR/tools/mt-bench/kubernetes/fixture-files/build-local.sh $TOOL $RUN/fixture10k 10000 2 $RUN/spec-10k.json $RUN/source.json \
  > $RUN/fixture10k.build.json 2> $RUN/fixture10k.build.err
cat $RUN/fixture10k.build.json; cat $RUN/fixture10k.receipt.json | python3 -c "import json,sys;r=json.load(sys.stdin);print(r['reference'],r['tenants'] if 'tenants' in r else '')"
```
Expect `"status":"BUILT"`, documents about 16.2 M entries (read-derived), and a receipt whose `reference` is
`$REG@sha256:...`. `export FIX=<that reference>`. Stop if the build fails.

## 2. Tools image (workstation, no spend)

```bash
mkdir $RUN/tools-ctx && cp $T/driver.cjs $T/resolve.cjs $T/sampler.cjs $T/converge-db.cjs $A2/templates.json $RUN/fixture10k/MANIFEST.json $RUN/tools-ctx/
docker build --cpuset-cpus 6-7 --build-arg APP_IMAGE=$APP -f $T/Dockerfile -t $REG:pgscale-tools-$(git -C $BR rev-parse --short=10 HEAD) $RUN/tools-ctx
docker push $REG:pgscale-tools-$(git -C $BR rev-parse --short=10 HEAD) | tail -1     # prints the digest
export TOOLS=$REG@sha256:<digest printed>
$T/k8s/render.sh $RUN/k8s $PGIMG $FIX $TOOLS
```

## 3. Safety timer (before any spend)

```bash
cat > $RUN/hardstop.sh <<EOF
#!/bin/sh
kubectl --context $CTX delete ns pgscale --wait=false
for p in pgs-load pgs-pg; do id=\$(doctl kubernetes cluster node-pool list $CLUSTER --format ID,Name --no-header | awk -v p=\$p '\$2==p{print \$1}'); [ -n "\$id" ] && doctl kubernetes cluster node-pool delete $CLUSTER \$id --force; done
EOF
chmod +x $RUN/hardstop.sh
systemd-run --user --unit=pgscale-hardstop --on-active=3h30min /bin/sh $RUN/hardstop.sh
systemctl --user list-timers pgscale-hardstop.timer --no-pager     # expect one timer, 5 h out
date -u +%FT%TZ > $RUN/spend-start.txt
```
5 h x $1.50/h = $7.50 is the absolute worst case if every later check fails; the stop rules below end earlier.

## 4. PostgreSQL pool (spend starts)

```bash
doctl kubernetes cluster node-pool create $CLUSTER --name pgs-pg --size g-16vcpu-64gb --count 1 \
  --taint pgscale=pg:NoSchedule --label lane=$LANE --tag $LANE -o json > $RUN/pool-pg.json
until $K get nodes -l doks.digitalocean.com/node-pool=pgs-pg 2>/dev/null | grep -q ' Ready'; do sleep 20; done; date -u +%FT%TZ > $RUN/pg-ready.txt
$K create ns pgscale && $K label ns pgscale lane=$LANE
doctl registry docker-config --read-write=false --expiry-seconds 28800 > $RUN/.dockercfg.json && chmod 600 $RUN/.dockercfg.json
$K -n pgscale create secret generic pgscale-pull --type=kubernetes.io/dockerconfigjson --from-file=.dockerconfigjson=$RUN/.dockercfg.json
$K -n pgscale create secret generic pgscale-pg --from-literal=password=$(openssl rand -hex 24)
cp $T/k8s/driver-config.10k.json $RUN/driver-config.json
$K -n pgscale create configmap pgscale-scripts --from-file=restore-job.sh=$T/k8s/restore-job.sh --from-file=pgcpu.sh=$T/pgcpu.sh --from-file=driver-config.json=$RUN/driver-config.json
$K apply -f $RUN/k8s/pg-restore.yaml
$K -n pgscale rollout status statefulset/pg --timeout=900s
```

## 5. Restore (about 88 min, read-derived from run d's 3,960 s x 1.33 at 4 streams)

```bash
$K apply -f $RUN/k8s/restore-job.yaml; date -u +%FT%TZ > $RUN/restore-start.txt
$K -n pgscale logs -f job/restore > $RUN/restore.log 2>&1 &
```
**After 60 minutes of restore** (or at `RESTORE_DONE`, whichever is first) create the load pool:
```bash
doctl kubernetes cluster node-pool create $CLUSTER --name pgs-load --size g-16vcpu-64gb --count 1 \
  --taint pgscale=load:NoSchedule --label lane=$LANE --tag $LANE -o json > $RUN/pool-load.json
```
Wait for `RESTORE_DONE` in `$RUN/restore.log` and `$K -n pgscale get job restore` COMPLETIONS 1/1.

## 6. Run settings, vacuum and analyze

```bash
$K apply -f $RUN/k8s/pg-run.yaml
$K -n pgscale rollout status statefulset/pg --timeout=900s
$K -n pgscale exec pg-0 -- psql -U postgres -d nightscout_compose_test -Atc "show wal_level; show shared_buffers; show track_io_timing; show shared_preload_libraries"
# expect: replica / 16GB / on / pg_stat_statements
time $K -n pgscale exec pg-0 -- vacuumdb -U postgres -d nightscout_compose_test -j 8 -z 2>&1 | tail -2
$K -n pgscale exec pg-0 -- psql -U postgres -d nightscout_compose_test -Atc "select pg_database_size(current_database())"
```

## 7. Points (about 76 min)

```bash
until $K get nodes -l doks.digitalocean.com/node-pool=pgs-load 2>/dev/null | grep -q ' Ready'; do sleep 20; done
$K apply -f $RUN/k8s/driver.yaml
$K -n pgscale wait --for=condition=Ready pod/driver --timeout=900s
$K -n pgscale exec driver -c driver -- sh -c 'sleep 90; cat /out/converge.json; cat /out/setup.json'
# expect converge.json {"converged":true,...}; setup.json absentLogins [], "labelled":{"labels":16,"tenants":10000,...}
```
Points: p5k (5,000 tenants, 15 min incl. 3 min ramp), p10k (10,000, 38 min incl. ramp), p10k-x1.5 (18 min), 1 min
apart. Every 10 minutes:
```bash
$K -n pgscale exec driver -c driver -- sh -c 'tail -1 /out/points.jsonl; tail -1 /out/driver-0.jsonl | cut -c1-400'
```
Done when `$K -n pgscale logs driver -c driver` shows `DRIVER_EXIT 0` (or another exit code: record it, go on to 8).

## 8. Collect (before teardown)

```bash
$K -n pgscale cp -c driver driver:/out $RUN/out
$K -n pgscale cp pg-0:/var/lib/postgresql/data/pgscale $RUN/pg
$K -n pgscale cp pg-0:/var/lib/postgresql/data/pgscale/../pgscale/restore $RUN/restore 2>/dev/null || $K -n pgscale exec pg-0 -- tar -C /var/lib/postgresql/data/pgscale -cf - restore | tar -C $RUN -xf -
$K get nodes -l lane=$LANE -o json > $RUN/nodes.json
cp $RUN/pg/pgcpu.jsonl $RUN/out/
python3 $T/report.py $RUN/out --reference /mnt/data/nightscout-workspace/artifacts/pg-scale-20261203/mix-d-steady.json --json $RUN/report.json > $RUN/report.txt
```
`$RUN/restore/postgres-password` and `ns_api_pg` are secrets: `rm` them after collection.

## 9-11. (reserved)

## 12. Teardown and verification

```bash
$K delete ns pgscale --wait=true --timeout=600s
for p in pgs-load pgs-pg; do id=$(doctl kubernetes cluster node-pool list $CLUSTER --format ID,Name --no-header | awk -v p=$p '$2==p{print $1}'); [ -n "$id" ] && doctl kubernetes cluster node-pool delete $CLUSTER $id --force; done
date -u +%FT%TZ > $RUN/spend-end.txt
sleep 120
doctl kubernetes cluster node-pool list $CLUSTER --format Name | grep -c pgs-    # expect 0
doctl compute droplet list --format Name | grep -c pgs-                          # expect 0
doctl compute volume list --format Name,Size | grep -c pvc-                      # expect the baseline count
doctl compute snapshot list --resource volume --format Name | wc -l              # expect the baseline count
doctl compute load-balancer list --format Name | wc -l                           # expect the baseline count (no Service of type LoadBalancer was made)
$K get pv | grep -c pgscale                                                      # expect 0
systemctl --user stop pgscale-hardstop.timer; rm -f $RUN/.dockercfg.json
```
A volume left (`pvc-...` that was not in the baseline): `doctl compute volume delete <id> --force`, then list again.

## Calibration (2A, workstation, reproduced, n = 1)

200-tenant r4 fixture (`fixture200`, 160 looping + 40 cgm-only, no deep slice) restored with `restore-local.sh` and run
d's tool image, converged with `converge-db.cjs`, PostgreSQL 16.16 (run d's image) on cores 6-7 with scaled settings
(shared_buffers 2GB), driver 2 workers, one point of 840 s (120 s ramp; window 660 s). Units 0 errors.

- Statements: 1,964 calls/s per 1k tenants against run d's 1,906 (ratio 1.03). Every replay class within 0.84-1.14 of
  run d per 1k (realtime control/lookup 0.84, realtime transaction control 1.14, the rest 0.97-1.08). Of 107 fine
  classes (role + statement text) above 0.5 calls/s per 1k, 85 are within 15 %, carrying 88 % of run d's calls.
- ms/call is lower than run d in most classes (exec 71 against 187 ms/s per 1k): a 200-tenant database on a
  workstation core, sweeps replayed with the capture's tenant list, and rows a commission-local fixture lacks. It is a
  shape check, not a cost prediction; 2B measures cost on the 10k fixture.
- Template fit: 98.8 % of run d's calls and 97.4 % of its exec time fall in classes the kinds reproduce; uncovered are
  sealed device-status day reads, a large device-status read, vcpool and secret-audit writes (fit.json).

Outputs (private): `/mnt/data/nightscout-workspace/artifacts/pg-scale-2a-20261203/calib/{report.txt,report.json,compare.json,out/}`.

## Cost estimate (read-derived; prices measured by `doctl compute size list` on 2026-12-03)

| item | hours | rate | cost |
|---|---:|---:|---:|
| PostgreSQL node `g-16vcpu-64gb` (pool 0.15 + pulls 0.1 + restore 1.5 + settings/vacuum 0.25 + points 1.3 + collect/teardown 0.2) | 3.5 | $0.75 | $2.63 |
| load node `g-16vcpu-64gb` (from 60 min into the restore to teardown) | 2.3 | $0.75 | $1.73 |
| volume 250 GiB do-block-storage ($0.10 per GiB-month) | 3.6 | $0.034 | $0.12 |
| **total** | | | **$4.48** |

Under the $6 ceiling with $1.52 margin (a restore 1 h longer adds $0.75). Registry storage for one ~4.6 GB fixture
image and one tools image is inside the existing subscription (read-derived).

## Stop rules

1. Any command or output not as written: stop, tear down (12), report. Do not edit manifests, settings or scripts.
2. Spend: at any check, `(now - spend-start) x $1.50/h + $0.15 >= $5.70` → tear down now, report what was measured.
3. Restore: no `RESTORE_DONE` 2 h 30 min after `restore-start.txt`, or the Job fails → tear down, report.
4. Driver: `CONVERGE_FAILED` in the driver log, `converge.json` without `"converged":true`, `setup.json` with `fatal` or
   a non-empty `absentLogins`, or (first 10-minute check) errors in more than 1% of units in `driver-0.jsonl` → tear
   down, report.
5. A point that writes `stop-backlog` (queue above 50,000 units) is a measured miss: let the driver continue to the next
   point, report it. Never rerun a point at more spend.
6. The hard-stop timer (step 3) is never cancelled before step 12 completes.
7. Nothing is pushed to Git; the outputs stay in `$RUN` (private).

## Outputs for 2C

`$RUN/out/{points.jsonl,driver-*.jsonl,pgstats.jsonl,statements.jsonl,pgcpu.jsonl,setup.json,cpu-model.txt}`,
`$RUN/pg/cpu-model.txt`, `$RUN/restore/{receipt.json,restore-seconds.txt,commission-seconds.txt}`, `$RUN/nodes.json`,
`$RUN/report.{txt,json}`, spend start/end stamps, pool JSONs.
