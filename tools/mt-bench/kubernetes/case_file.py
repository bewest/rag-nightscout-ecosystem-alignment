"""One case file holds every input of a native rehearsal or paid point; the campaign manifest is derived from it.

A case file (JSON, version 1) names the pins (core and deploy by commit, harness, fixture builder, controller and
application images), the storage layout, tenant count, slice counts, the evaluator settings source and the target. Nothing of
these is edited in source: `build_manifest` applies the case file to a base campaign manifest (the template, evidence
store, controller resources, workload and resource model come from it) and returns the campaign manifest that
campaign.py renders. `rehearse.py` renders and fits it.

Targets:
  paid      provider node pools named in the base manifest (renamed to the campaign), created by the launcher
  prepaid   an owned namespace pinned to named, already-paid nodes; no provider pool is created or retired, so
            nodePools is empty and absence is the namespaces, claims, volumes and control objects (campaign.py census)
  kind      a local kind cluster: no node selectors

The evaluator and api roleEnv are always the base manifest's standard.caseDefaults.binding.roleEnv (the campaign case
defaults); a case file cannot carry its own copy. One exception, for C5(8) density experiments: `evaluator.residentMax`
(a count) is appended to the evaluator rows as NS_EVALUATOR_RESIDENT_MAX, replacing the binding's rendered limit.
"""
import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined'), str(HERE / 'connectors')]
import evidence_bucket
import stage_bounds
import tenant_sets
import rolling_restart
TARGETS = ('paid', 'prepaid', 'kind')
# Core and deploy are pinned by commit only. Their checkout is derived from the commit: a detached worktree made once per
# commit and never moved, so no case names a shared, mutable worktree. The render reads it, and controller-image/build.sh
# places the same commit at the same path inside the controller image (the controller re-renders from it).
WORKSPACE = Path('/mnt/data/nightscout-workspace')
PIN_REPOSITORIES = {'core': 'cgm-remote-monitor', 'deploy': 'nightscout-deploy'}
LAYOUTS = ('document', 'lean')
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'sha256:[0-9a-f]{64}')
NAME = re.compile(r'[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?')
HOST_LABEL = 'kubernetes.io/hostname'
POOL_LABEL = 'doks.digitalocean.com/node-pool'
TOP = {'version', 'name', 'campaign', 'caseName', 'base', 'pins', 'storageLayout', 'tenants', 'slices', 'apiReplicas',
       'pools', 'postgresSizing', 'resources', 'controllerResources', 'postgresSettings', 'evaluator', 'workload', 'population', 'freshCopy', 'store', 'target', 'launch', 'notes', 'storageKeysNamespace',
       'runProfile', 'sets', 'k3', 'stageBounds', 'catalogue', 'rollingRestart', 'points', 'evaluatorTenantsPerSlice'}
TOP |= {'encoder'}         # the catalogue encoder's VERSION (core lib/storage/catalogue-encoder.js) the fixture is keyed by
TOP |= {'capacityModel'}   # R5-CM: {scenario, overlays}, the pre-registered capacity prediction (a signal, never a gate)
TOP |= {'cohortMove'}      # cohort_move.py: a migrating cohort loading history inside the window (C5(4); M1 (a), M2)
TOP |= {'catchupAlarms'}   # catchup_alarms.py: time-driven alarms for a share of tenants, gated in the catch-up (C5(1))
TOP |= {'nodeLoss'}        # node_loss.py: the standalone node-loss run (C5(4)(3), C5(6)); off unless present
TOP |= {'rerunSnapshot'}   # rerun_snapshot.py: {snapshotClass[, from]}: capture at LOADED, or restore a same-day rerun from it
# nodeLoss.snapshot names the capacity run's PostgreSQL VolumeSnapshot the run restores from (C5(5)). It is a placeholder
# until the snapshot claim path (lane R6-RESTONLY) merges: null is accepted here and the paid launch refuses it.
NODE_LOSS_CASE_FIELDS = {'snapshot'}
# Evaluator K follows the inputs (C5(6), 2026-12-04). A case either authors slices.evaluator or gives evaluatorTenantsPerSlice
# and leaves K to the deploy binding (K = ceil(tenantCount / target)); the harness derives the same K. The one bound is core's
# slice limit (lib/pool-membership/slice.js MAX_MEMBERS, 1024: owner-marker packing), which the binding also refuses above.
MAX_EVALUATOR_K = 1024
# Decision run-profiles-by-question: a storage-and-latency case primes no viewer sockets (and has no priming stage);
# a service-envelope case primes the base manifest's viewers. The default keeps today's primed case.
RUN_PROFILES = ('storage-latency', 'service-envelope')


# A K case (round 3) is one with `sets`: the served and follower tenants of one frozen 3k run. Its refusals happen at
# validation, before the workload is entered.
WARMUP = re.compile('warm', re.I)


def k_case(case):
    return 'sets' in case


LAUNCH_FIELDS = {'context', 'ownerLabel', 'appHourlyUsd', 'pgHourlyUsd', 'appCount', 'pgCount', 'ceilingUsd', 'port',
                 'storeCapacityGiB', 'pgTaint', 'appShape', 'pgShape'}
# Node shapes the paid launcher may create (provider size slugs); the case file names one for each pool.
LAUNCH_SHAPES = {'g-4vcpu-16gb', 'g-8vcpu-32gb', 'g-16vcpu-64gb', 'm-8vcpu-64gb', 'm-16vcpu-128gb'}


class CaseError(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise CaseError(code)


def _evaluator_env():
    spec = importlib.util.spec_from_file_location('evaluator_env', HERE / 'evaluator_env.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pin_checkout(part, commit):
    """The derived checkout of a core or deploy commit: <workspace>/worktrees/pins/<repository>/<commit40>."""
    need(part in PIN_REPOSITORIES and SHA.fullmatch(str(commit)), 'CASE_PIN_' + str(part).upper())
    return WORKSPACE / 'worktrees' / 'pins' / PIN_REPOSITORIES[part] / commit


def read(path):
    return json.loads(Path(path).read_bytes())


def validate(case):
    need(isinstance(case, dict) and case.get('version') == 1, 'CASE_VERSION')
    need(set(case) <= TOP, 'CASE_UNKNOWN_FIELD:' + ','.join(sorted(set(case) - TOP)))
    for key in ('name', 'campaign', 'caseName', 'base', 'pins', 'storageLayout', 'tenants', 'slices', 'evaluator',
                'freshCopy', 'target'):
        need(key in case, 'CASE_MISSING:' + key)
    need(NAME.fullmatch(case['campaign']) and NAME.fullmatch(case['caseName']), 'CASE_NAME')
    # The api is a RollingUpdate behind a PodDisruptionBudget (deploy 6af2c0a60): its render refuses fewer than two replicas.
    need('apiReplicas' not in case or (type(case['apiReplicas']) is int and 2 <= case['apiReplicas'] <= 16), 'CASE_API_REPLICAS')
    need(case['storageLayout'] in LAYOUTS, 'CASE_STORAGE_LAYOUT')
    # The lean layout is selected by the storage keys namespace (binding input, deploy NS_STORAGE_KEYS_NAMESPACE); the
    # document layout carries none. Either restores its fixture files with any number of COPY streams.
    keys = case.get('storageKeysNamespace')
    if case['storageLayout'] == 'lean':
        need(isinstance(keys, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,40}', keys), 'CASE_LEAN_STORAGE_KEYS_NAMESPACE')
    else:
        need(keys is None, 'CASE_DOCUMENT_HAS_STORAGE_KEYS_NAMESPACE')
    need(type(case['tenants']) is int and case['tenants'] > 0, 'CASE_TENANTS')
    need(len(case['campaign']) <= 20, 'CASE_NAME')
    slices = case['slices']
    target = case.get('evaluatorTenantsPerSlice')
    need(set(slices) == ({'realtime'} if target is not None else {'evaluator', 'realtime'})
         and all(type(v) is int and v > 0 for v in slices.values()), 'CASE_SLICES')
    need(target is None or (type(target) is int and target >= 1), 'CASE_EVALUATOR_TENANTS_PER_SLICE')
    need(1 <= evaluator_k(case) <= MAX_EVALUATOR_K, 'CASE_EVALUATOR_K_ABOVE_%d' % MAX_EVALUATOR_K)
    evaluator = case['evaluator']
    need(isinstance(evaluator, dict) and evaluator.get('roleEnv') == 'campaign-defaults'
         and set(evaluator) <= {'roleEnv', 'residentMax'}, 'CASE_EVALUATOR_ENV_MUST_BE_CAMPAIGN_DEFAULTS')
    # C5(8) density experiments (signals only): the evaluator resident limit below the tenants a slice owns. Core
    # evaluator-config.js accepts 1-999999; the deploy binding lets a roleEnv row of the same name replace its rendered
    # residentMax (deploy 4b85f3b components.libsonnet:77, check/profiles.test.js:219).
    need('residentMax' not in evaluator or (type(evaluator['residentMax']) is int and 1 <= evaluator['residentMax'] <= 999999),
         'CASE_EVALUATOR_RESIDENT_MAX')
    pins = case['pins']
    need({'core', 'deploy', 'harness', 'builder', 'appImage', 'postgresImage', 'controllerImage'} <= set(pins), 'CASE_PINS')
    for part in ('core', 'deploy'):
        need(isinstance(pins[part], dict) and 'checkout' not in pins[part], 'CASE_PIN_CHECKOUT_IS_DERIVED:' + part)
        need(set(pins[part]) == {'commit'} and SHA.fullmatch(str(pins[part]['commit'])), 'CASE_PIN_' + part.upper())
    need(SHA.fullmatch(pins['harness']), 'CASE_PIN_HARNESS')
    for part in ('appImage', 'postgresImage'):
        need(re.search('@' + DIGEST.pattern + '$', pins[part].get('reference', '')) and DIGEST.fullmatch(pins[part].get('imageId', '')),
             'CASE_PIN_' + part.upper())
    need(pins['controllerImage'] is None or re.search('@' + DIGEST.pattern + '$', pins['controllerImage'])
         or pins['controllerImage'].startswith('kind.local/'), 'CASE_PIN_CONTROLLER')
    target = case['target']
    need(target.get('kind') in TARGETS, 'CASE_TARGET_KIND')
    # The evidence store: in-cluster (default; `capacityGiB` sizes its volume) or an external bucket (evidence_bucket.py),
    # which has no store namespace, no store pod and no store volume to size.
    store = case.get('store', {})
    need(isinstance(store, dict) and set(store) <= {'capacityGiB', 'external'}, 'CASE_STORE_FIELDS')
    external = evidence_bucket.of_case(case)
    if external is not None:
        need('capacityGiB' not in store, 'CASE_EXTERNAL_STORE_HAS_NO_CAPACITY')
        try:
            evidence_bucket.validate(external, target['kind'])
            evidence_bucket.bucket_name(external, case['campaign'])
        except evidence_bucket.Refused as error:
            raise CaseError('CASE_' + str(error)) from None
        need(not {'storeNamespace', 'storeStorageClass'} & set(target), 'CASE_EXTERNAL_STORE_HAS_NO_STORE_NAMESPACE')
    launch = case.get('launch')
    if target['kind'] == 'paid':
        # The paid launcher's admission is derived from the case file (paid_launcher.admission), never from a prior attempt.
        fields = LAUNCH_FIELDS - {'storeCapacityGiB'} if external is not None else LAUNCH_FIELDS
        need(isinstance(launch, dict) and set(launch) == fields, 'CASE_LAUNCH_FIELDS')
        need(all(isinstance(launch[k], str) and launch[k] for k in ('context', 'ownerLabel', 'pgTaint')), 'CASE_LAUNCH_TEXT')
        need(launch['appShape'] in LAUNCH_SHAPES and launch['pgShape'] in LAUNCH_SHAPES, 'CASE_LAUNCH_SHAPE')
        need(all(type(launch[k]) in (int, float) and launch[k] > 0 for k in
                 ('appHourlyUsd', 'pgHourlyUsd', 'appCount', 'pgCount', 'ceilingUsd', 'port', 'storeCapacityGiB') if k in launch), 'CASE_LAUNCH_NUMBERS')
    else:
        need(launch is None, 'CASE_LAUNCH_ONLY_FOR_PAID')
    if target['kind'] == 'prepaid':
        nodes = target.get('nodes')
        need(isinstance(nodes, dict) and {'big', 'small'} == set(nodes), 'CASE_PREPAID_NODES')
        need(all(NAME.fullmatch(n) for n in nodes.values()) and nodes['big'] != nodes['small'], 'CASE_PREPAID_NODE_NAMES')
        place = target.get('placement')
        roles = {'controller', 'postgres', 'loadJob'} | (set() if external is not None else {'store'})
        need(isinstance(place, dict) and set(place) == roles
             and all(v in ('big', 'small') for v in place.values()), 'CASE_PREPAID_PLACEMENT')
        need(isinstance(target.get('pullSecretSource'), dict) and set(target['pullSecretSource']) == {'namespace', 'name'},
             'CASE_PREPAID_PULL_SECRET_SOURCE')
        need(external is not None or (target.get('storeNamespace') and NAME.fullmatch(target['storeNamespace'])),
             'CASE_PREPAID_STORE_NAMESPACE')
    if target['kind'] == 'kind':
        # A kind target names only what its run creates: the store namespace and class, and the pull secret source.
        need(set(target) <= {'kind', 'storeNamespace', 'storeStorageClass', 'pullSecretSource'}, 'CASE_KIND_TARGET_FIELDS')
        need('storeNamespace' not in target or NAME.fullmatch(target['storeNamespace']), 'CASE_KIND_STORE_NAMESPACE')
        need('storeStorageClass' not in target or NAME.fullmatch(target['storeStorageClass']), 'CASE_KIND_STORE_CLASS')
        need('pullSecretSource' not in target or (isinstance(target['pullSecretSource'], dict)
             and set(target['pullSecretSource']) == {'namespace', 'name'}), 'CASE_KIND_PULL_SECRET_SOURCE')
    # The workload may never carry the retired time-only drain (decision drain-ends-on-condition); a case refuses it
    # instead of dropping it silently.
    need('drainSeconds' not in case.get('workload', {}), 'CASE_DRAIN_SECONDS')
    if 'stageBounds' in case:
        try:
            stage_bounds.validate(case['stageBounds'])
        except ValueError:
            need(False, 'CASE_STAGE_BOUNDS')
    if 'points' in case:
        pts = case['points']
        need(isinstance(pts, list) and pts and all(isinstance(x, dict) and set(x) <= {'servedTenants', 'loadSeconds'} and 'servedTenants' in x
             and type(x['servedTenants']) is int and x['servedTenants'] > 0
             and ('loadSeconds' not in x or (type(x['loadSeconds']) is int and x['loadSeconds'] > 0)) for x in pts), 'CASE_POINTS')
        need(len({x['servedTenants'] for x in pts}) == len(pts), 'CASE_POINTS')
        need(k_case(case) and all(x['servedTenants'] < tenant_sets.size(tenant_sets.validate(case['sets'], case['tenants'])['served'])
                                  for x in pts), 'CASE_POINTS_SERVE_A_PREFIX_OF_THE_SERVED_SET')
    if 'rollingRestart' in case:
        try:
            rolling_restart.validate(case['rollingRestart'], restart_slices(case))
        except ValueError:
            need(False, 'CASE_ROLLING_RESTART')
        need(case.get('runProfile', 'service-envelope') == 'service-envelope', 'CASE_ROLLING_RESTART_NEEDS_VIEWERS')
    if 'capacityModel' in case:
        spec = case['capacityModel']
        need(isinstance(spec, dict) and set(spec) <= {'scenario', 'overlays'} and isinstance(spec.get('scenario'), str)
             and isinstance(spec.get('overlays', []), list) and all(isinstance(o, str) for o in spec.get('overlays', [])), 'CASE_CAPACITY_MODEL')
    # Earlier points copy the final profile; the cohort and the alarm subset belong to one point, so neither combines with points.
    need(not ('points' in case and ('cohortMove' in case or 'catchupAlarms' in case)), 'CASE_COHORT_OR_ALARMS_WITH_POINTS')
    if 'rerunSnapshot' in case:
        import rerun_snapshot
        try:
            rerun_snapshot.validate(case['rerunSnapshot'])
        except ValueError:
            need(False, 'CASE_RERUN_SNAPSHOT')
    if 'nodeLoss' in case:
        import node_loss
        spec = case['nodeLoss']
        need(isinstance(spec, dict) and (spec.get('snapshot') is None or (isinstance(spec['snapshot'], str) and re.fullmatch(r'[a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?', spec['snapshot']))),
             'CASE_NODE_LOSS_SNAPSHOT')
        try:
            node_loss.validate({k: v for k, v in spec.items() if k not in NODE_LOSS_CASE_FIELDS},
                               case.get('workload', {}).get('loadSeconds'))
        except ValueError:
            need(False, 'CASE_NODE_LOSS')
        # Droplet loss only on the run's own paid pools; a shared cluster loses only the run's own pods.
        need((spec['mode'] == 'droplet') == (case['target']['kind'] == 'paid'), 'CASE_NODE_LOSS_MODE_FOR_TARGET')
        # A run of its own (C5(4)(3)): no rolling restart, cohort or earlier points beside it.
        need(not any(field in case for field in ('rollingRestart', 'cohortMove', 'points')), 'CASE_NODE_LOSS_RUNS_ALONE')
    if 'cohortMove' in case:
        import cohort_move
        try:
            cohort_move.validate(case['cohortMove'], case.get('workload', {}).get('loadSeconds'))
        except ValueError as error:
            need(False, 'CASE_COHORT_MOVE:' + str(error))
        # The cohort's sites are the synthetic upstream's (connectors/stage.py), which runs with the follower set.
        need(k_case(case) and case['sets'].get('follower'), 'CASE_COHORT_MOVE_NEEDS_THE_FOLLOWER_UPSTREAM')
    if 'catchupAlarms' in case:
        import catchup_alarms
        try:
            catchup_alarms.validate(case['catchupAlarms'])
        except ValueError as error:
            need(False, 'CASE_CATCHUP_ALARMS:' + str(error))
        # The clock starts at the fresh-copy restore's pending mark.
        need('freshCopy' in case, 'CASE_CATCHUP_ALARMS_NEED_A_FRESH_COPY')
    if k_case(case):
        validate_k(case)
    else:
        need('k3' not in case and 'catalogue' not in case and 'encoder' not in case, 'CASE_K_FIELD_WITHOUT_SETS')
    return case


def validate_k(case):
    """The K profile (service-envelope): disjoint served and follower sets inside the roster, a follower count that is the
    follower set, no warm-up before the window and no time-only drain."""
    try:
        parsed = tenant_sets.validate(case['sets'], case['tenants'])
    except ValueError as error:
        raise CaseError('CASE_' + str(error)[len('K8S_'):]) from error
    need(case.get('runProfile', 'service-envelope') == 'service-envelope', 'CASE_K_RUN_PROFILE')
    k3 = case.get('k3')
    need(isinstance(k3, dict) and set(k3) == {'count', 'cadenceSeconds'}
         and all(type(v) is int and v > 0 for v in k3.values()), 'CASE_K3')
    need(k3['count'] == tenant_sets.size(parsed['follower']), 'CASE_K3_COUNT_IS_THE_FOLLOWER_SET')
    # (b) a warm-up storage request before the window: the workload is catch-up, connection setup, the window.
    workload = case.get('workload', {})
    need(not any(WARMUP.search(key) for key in workload), 'CASE_WARMUP_BEFORE_WINDOW')
    catalogue = case.get('catalogue')
    need(isinstance(catalogue, dict) and catalogue and all(isinstance(k, str) and re.fullmatch('[0-9a-f]{64}', str(v))
         for k, v in catalogue.items()), 'CASE_CATALOGUE')
    # A lean fixture is written by the core's catalogue encoder; the case names the encoder version it was frozen with.
    if case.get('storageLayout') == 'lean' or 'encoder' in case:
        need(re.fullmatch('[0-9a-f]{16}', str(case.get('encoder'))), 'CASE_ENCODER')


def load(path):
    return validate(read(path))


def fresh_options(case, builder, base_options):
    fc = case['freshCopy']
    need(set(fc) <= {'streams', 'loadSeconds', 'millicpu', 'memoryMiB', 'postgresGiB', 'storageClass'}, 'CASE_FRESH_COPY_FIELDS')
    options = dict(base_options or {}, **fc)
    options.update(image=builder['reference'], imageId=builder['imageId'])
    return options


def _rename(value, old, new):
    if isinstance(value, str):
        return value.replace(old, new)
    if isinstance(value, list):
        return [_rename(v, old, new) for v in value]
    if isinstance(value, dict):
        return {_rename(k, old, new): _rename(v, old, new) for k, v in value.items()}
    return value


def restart_slices(case):
    """{role: K} for a rolling restart's per-slice allowance; a case that sets sliceSeconds authors the K it sizes for."""
    by_slice = (case.get('rollingRestart') or {}).get('sliceSeconds')
    if not by_slice:
        return None
    need(isinstance(case.get('slices'), dict) and all(type(case['slices'].get(r)) is int for r in by_slice if r != 'evaluator')
         and ('evaluator' not in by_slice or 'evaluatorTenantsPerSlice' in case or type(case['slices'].get('evaluator')) is int),
         'CASE_ROLLING_RESTART_SLICES')
    return {role: evaluator_k(case) if role == 'evaluator' else case['slices'][role] for role in by_slice}


def evaluator_k(case):
    """Evaluator slices: authored, or derived from evaluatorTenantsPerSlice as the deploy binding derives it."""
    target = case.get('evaluatorTenantsPerSlice')
    return case['slices']['evaluator'] if target is None else max(1, -(-case['tenants'] // target))


def tenants_per_slice(case):
    return case['tenants'] / evaluator_k(case)


def build_manifest(case, *, check_git=True):
    """The campaign manifest for a case file. Pure apart from reading the base manifest, the builder receipt and,
    with check_git, `git rev-parse HEAD` of the derived core and deploy checkouts."""
    import fresh_copy
    validate(case)
    m = copy.deepcopy(read(case['base']))
    old = m['campaign']
    pins = case['pins']
    if case['campaign'] != old:
        m = _rename(m, old, case['campaign'])
    m['campaign'] = case['campaign']
    m['cases'] = [{'name': case['caseName']}]
    s = m['standard']
    s.pop('fixture', None)
    s['namespacePrefix'] = 'ns-synth-'
    m['pullSecret'] = 'registry-' + m['campaign']
    # Pins.
    checkout = {part: pin_checkout(part, pins[part]['commit']) for part in PIN_REPOSITORIES}
    s['core'] = str(checkout['core'])
    s['binding'] = str(checkout['deploy'])
    s['images'] = {'app': {'core': pins['core']['commit'], 'deploy': pins['deploy']['commit'], **pins['appImage']},
                   'postgres': dict(pins['postgresImage'])}
    profile = s['profile']
    profile['referencePins'] = {'bindingCommit': pins['deploy']['commit'], 'core': pins['core']['commit'],
                                'deploy': pins['deploy']['commit']}
    need(pins['controllerImage'], 'CASE_CONTROLLER_IMAGE_REQUIRED')
    m['controllerImage'] = pins['controllerImage']
    # Population and workload.
    pop = profile['population']
    pop['provisionedTenants'] = pop['ordinaryRosterTenants'] = case['tenants']
    pop.update(case.get('population', {}))
    if k_case(case):
        # Served and follower tenants are named sets of the roster in host order (connectors.py reads sets.follower,
        # not the roster tail); the ordinary roster is the served prefix and the connector share is the follower set.
        parsed = tenant_sets.validate(case['sets'], case['tenants'])
        pop.update(sets=copy.deepcopy(case['sets']), ordinaryRosterTenants=tenant_sets.size(parsed['served']),
                   connectorShare=tenant_sets.size(parsed['follower']) / case['tenants'])
        # The import set is the fixture's unseeded tail (H9b): the restore receipt's history must carry the same count.
        if 'history' in profile:
            profile['history'].pop('unseededTailTenants', None)
        if parsed['import']:
            need(isinstance(profile.get('history'), dict), 'CASE_IMPORT_SET_NEEDS_A_FIXTURE_HISTORY')
            profile['history']['unseededTailTenants'] = tenant_sets.size(parsed['import'])
        # (c) a K case starts from a base that has no time-only drain; it is refused, not dropped.
        need('drainSeconds' not in profile['workload'], 'CASE_DRAIN_SECONDS_IN_BASE')
    # Base manifests written before decision drain-ends-on-condition carry the retired fixed window.
    profile['workload'].pop('drainSeconds', None)
    base_load_seconds = profile['workload'].get('loadSeconds')
    profile['workload'].update(case.get('workload', {}))
    # A case window longer than its base's lengthens the controller's window by the difference (a shorter one keeps the
    # base's window, as before).
    longer_window = (profile['workload']['loadSeconds'] - base_load_seconds
                     if type(base_load_seconds) is int and type(profile['workload'].get('loadSeconds')) is int else 0)
    if longer_window > 0:
        profile['phases']['workSeconds'] += longer_window
    if k_case(case) and case.get('runProfile', 'service-envelope') == 'service-envelope':
        # The measured point's viewer sockets follow its served set, as each earlier point's do (workloads/profile.py
        # stock_viewers); the probe binds that many. A case value that disagrees is refused, not left to the run.
        from workloads import profile as workload_profile
        viewers = workload_profile.stock_viewers(profile['workload'], profile['population']['ordinaryRosterTenants'])
        need(case.get('workload', {}).get('logicalPollingClients', viewers) == viewers, 'CASE_K_VIEWERS_FOLLOW_THE_SERVED_SET:%d' % viewers)
        profile['workload']['logicalPollingClients'] = viewers
    for field in ('cohortMove', 'catchupAlarms'):
        if field in case:
            profile['workload'][field] = copy.deepcopy(case[field])
    run_profile = case.get('runProfile', 'service-envelope')
    need(run_profile in RUN_PROFILES, 'CASE_RUN_PROFILE')
    profile['workload']['runProfile'] = run_profile
    if run_profile == 'storage-latency':
        profile['workload']['logicalPollingClients'] = 0
        profile['workload'].pop('viewerSetup', None)
    if 'nodeLoss' in case:
        profile['workload']['nodeLoss'] = {k: v for k, v in case['nodeLoss'].items() if k not in NODE_LOSS_CASE_FIELDS}
    if 'rollingRestart' in case:
        # The measured window is the case's loadSeconds; the load runs on for the restart segment (plan section 9).
        need(type(profile['workload'].get('loadSeconds')) is int, 'CASE_ROLLING_RESTART_LOAD_SECONDS')
        spec = dict(case['rollingRestart'], windowSeconds=profile['workload']['loadSeconds'])
        if 'sliceSeconds' in spec:
            spec['roleSeconds'] = rolling_restart.allowances(spec, restart_slices(case))
        profile['workload']['rollingRestart'] = spec
        profile['workload']['loadSeconds'] += spec['segmentSeconds']
    # The restart segment lengthens the measured point's load, so it lengthens the controller's window by the same amount.
    points_extra = case['rollingRestart']['segmentSeconds'] if 'rollingRestart' in case else 0
    points_extra += max(0, longer_window)
    if 'points' in case:
        # Segments before the measured one run on the same restore (plan: a 1k served segment, then the window). The case's
        # profile is the last point; each earlier point is the same profile at a smaller served prefix, without the restart.
        from workloads import profile as workload_profile
        final = profile
        served_now = final['population']['ordinaryRosterTenants']
        earlier = []
        for spec in case['points']:
            count = spec['servedTenants']
            base = copy.deepcopy(final)
            base['workload'].pop('rollingRestart', None)
            base['workload']['loadSeconds'] = spec.get('loadSeconds', case.get('workload', {}).get('loadSeconds', base['workload']['loadSeconds']))
            earlier.append(workload_profile.active_profile(base, count, 'active-%d' % count))
        final['workload']['pointId'] = 'active-%d' % served_now
        s['profile'] = earlier[0]
        s['caseDefaults']['nextPoints'] = [*earlier[1:], final]
        # Each earlier point adds its whole budget grant (budget.point: attach, catch-up, priming, jwt setup, load, drain, export)
        # to the controller's window: the campaign preflight charges each earlier point exactly that.
        points_extra += sum(__import__('budget').point(p)['seconds'] for p in earlier)
        # Each point's work window is its own budget grant, as the case render sets it (standard_case: workSeconds = the
        # plan row). The base's window covers neither the restart segment nor a longer load: the controller validates every
        # point's window against its own load before the grant replaces it (workloads/profile.py K8S_LOAD_WORK_WINDOW).
        for point in (*earlier, final):
            point['phases']['workSeconds'] = __import__('budget').point(point)['seconds']
    elif 'rollingRestart' in case and 'phases' in profile:
        # A single measured point with a restart: the same rule, since the restart segment lengthens its load past the
        # base's window (10k day-2 case, 2026-12-04: work 5,966 s under a load of 6,030 s).
        profile['phases']['workSeconds'] = __import__('budget').point(profile)['seconds']
    if k_case(case):
        need(profile['workload'].get('driverShape') in ('looping-v1', 'looping-v2'), 'CASE_SETS_REQUIRE_LOOPING_DRIVER')
        need(profile['workload'].get('catchupGate') is not None, 'CASE_K_CATCHUP_GATE')
    if 'stageBounds' in case:
        s['stageBounds'] = dict(case['stageBounds'])
    base_tenants = read(case['base'])['standard']['profile']['population']['provisionedTenants']
    # Binding: slices, api, pools, sizing; the evaluator and api roleEnv come from the campaign case defaults.
    binding = s['caseDefaults']['binding']
    env_module = _evaluator_env()
    campaign_env = env_module.role_env({'standard': {'caseDefaults': {'binding': binding}}})
    binding['slices'] = dict(case['slices'])
    if case.get('evaluatorTenantsPerSlice') is not None:
        # K is the deploy binding's: no authored slices.evaluator, which would override the target.
        binding['evaluatorTenantsPerSlice'] = case['evaluatorTenantsPerSlice']
    if 'apiReplicas' in case:
        binding['apiReplicas'] = case['apiReplicas']
    if 'pools' in case:
        binding['pools'] = dict(case['pools'])
    if 'postgresSizing' in case:
        binding['postgresSizing'] = case['postgresSizing']
    binding['roleEnv'] = campaign_env
    if 'residentMax' in case['evaluator']:
        # C5(8): appended after the campaign rows; the binding drops its rendered row of the same name. The campaign
        # roleEnv itself still may not set it (evaluator_env.role_env above).
        binding['roleEnv'] = dict(campaign_env, evaluator=[*campaign_env['evaluator'],
                                  {'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': str(case['evaluator']['residentMax'])}])
    if case['storageLayout'] == 'lean':
        binding['storageKeysNamespace'] = case['storageKeysNamespace']
    # Explicit request overrides are case inputs (never silent): they are written to the manifest and to verify.json.
    for role, spec in case.get('resources', {}).items():
        binding.setdefault('resources', {}).setdefault(role, {}).update(copy.deepcopy(spec))
    if 'controllerResources' in case:
        m['controllerResources'] = copy.deepcopy(case['controllerResources'])
    if 'postgresSettings' in case:
        binding['postgresSettings'] = dict(case['postgresSettings'])
    # Fixture image (pins.builder.receipt) and its restore.
    builder = read(pins['builder']['receipt'])
    # The fixture is keyed by what it depends on, not by the commits it was built at (brittle-check-removal: run identity
    # is the image digest plus the run configuration): the catalogue ledgers and the encoder (K case, below), the
    # generator spec and the layout. The restore refuses the same mismatches again (restore.cjs ENCODER_VERSION,
    # FIXTURE_FILES_CATALOGUE, FIXTURE_FILES_SPEC).
    layout = builder.get('storageLayout', 'document')
    need(layout == case['storageLayout'], 'CASE_STORAGE_LAYOUT_BUILDER:' + layout)
    # A fixture image (fixture-files) is built for one roster size; its restore refuses any other.
    need(builder.get('tenants', case['tenants']) == case['tenants'], 'CASE_FIXTURE_TENANTS')
    # The restore refuses a history spec other than the fixture key's generator (restore.cjs FIXTURE_FILES_SPEC) only
    # once the cluster is up; a receipt from fixture-files/receipt.py carries that generator, so the case refuses it here.
    if 'generator' in builder:
        spec = {k: v for k, v in (profile.get('history') or {}).items() if k != 'anchorUnixMs'}
        need(spec == builder['generator'], 'CASE_FIXTURE_HISTORY_SPEC')
    if k_case(case):
        # (a) the fixture's catalogue ledgers are the ones the case was frozen with (the freeze notice's digests); the
        # restore itself refuses a database whose ledgers differ (restore.cjs FIXTURE_FILES_CATALOGUE).
        need(builder.get('catalogue') == case['catalogue'], 'CASE_CATALOGUE_MISMATCH')
        need(builder.get('encoder') == case.get('encoder'), 'CASE_ENCODER_MISMATCH')
    if check_git:
        # The derived checkout (the render reads it and the controller image carries it at the same path) must exist and
        # stand at its commit, or the case is refused before anything is rendered. The builder's harness commit is not
        # compared with pins.harness: the fixture is keyed by what it depends on (above), not by build commits.
        for part, path in checkout.items():
            head = subprocess.run(['git', '-C', str(path), 'rev-parse', 'HEAD'], capture_output=True, text=True)
            need(head.returncode == 0 and head.stdout.strip() == pins[part]['commit'],
                 'CASE_PIN_CHECKOUT_%s: %s is not a checkout at %s; make it once with: git -C <%s clone> worktree add '
                 '--detach %s %s' % (part.upper(), path, pins[part]['commit'], PIN_REPOSITORIES[part], path, pins[part]['commit']))
    s['freshCopy'] = options = fresh_options(case, builder, s.get('freshCopy'))
    if 'rerunSnapshot' in case:
        s['rerunSnapshot'] = dict(case['rerunSnapshot'])
    # Store.
    if evidence_bucket.of_case(case) is not None:
        m['store'] = evidence_bucket.manifest_store(evidence_bucket.of_case(case), case['campaign'])
    elif 'capacityGiB' in case.get('store', {}):
        m['store'].update(capacityBytes=case['store']['capacityGiB'] * 1024**3)
    # The case window: base window plus the fresh COPY grant (the base manifest has not had it added).
    base_grant = 0
    m['caseDeadlineSeconds'] = read(case['base'])['caseDeadlineSeconds'] + fresh_copy.grant(options)['seconds'] - base_grant + points_extra
    apply_target(m, case)
    return m


def hostname(node):
    return {HOST_LABEL: node}


def prepaid_placement(case):
    t = case['target']
    nodes = t['nodes']
    node = lambda role: nodes[t['placement'][role]]
    both = [nodes['big'], nodes['small']]
    shared = {'nodeSelector': {}, 'affinity': {'nodeAffinity': {'requiredDuringSchedulingIgnoredDuringExecution': {
        'nodeSelectorTerms': [{'matchExpressions': [{'key': HOST_LABEL, 'operator': 'In', 'values': both}]}]}}}}
    # The fresh COPY Job writes into PostgreSQL's own node.
    by_workload = {'postgres': {'nodeSelector': hostname(node('postgres'))},
                   'bulk-fixture': {'nodeSelector': hostname(node('postgres'))}}
    if evaluator_k(case) > 1:
        spread = copy.deepcopy(shared)
        spread['topologySpreadConstraints'] = [{
            'maxSkew': 1, 'minDomains': 2, 'topologyKey': HOST_LABEL, 'whenUnsatisfiable': 'DoNotSchedule',
            'nodeAffinityPolicy': 'Honor',
            'labelSelector': {'matchLabels': {'app.kubernetes.io/component': 'evaluator',
                                              'nightscout.org/run-id': '%s-%s-a1' % (case['campaign'], case['caseName']),
                                              # Its own set only (deploy k-change-sets invariant, A1-FIXES): a spread that
                                              # counted the old set put both new Pods on one node (K-CHANGE-A1-DRILL).
                                              'nightscout.org/slices': str(evaluator_k(case))}}}]
        by_workload['evaluator'] = spread
    return shared, by_workload


PAID_TAINT_KEY = 'nightscout.org/paid-run'


def paid_taint(campaign):
    """The NoSchedule taint both paid pools carry, key=value:Effect. Only this run's own pods tolerate it (a pod of
    another lane on the shared cluster is not admitted to the paid nodes; r6p3k's pools were shared with a peer's pod)."""
    return '%s=%s:NoSchedule' % (PAID_TAINT_KEY, campaign)


def tolerates(pod_spec, taints):
    """True when every (key, value, effect) taint in `taints` is tolerated by the pod spec (Equal or Exists)."""
    def one(taint):
        key, value, effect = taint
        for t in pod_spec.get('tolerations') or ():
            if t.get('effect') not in (None, '', effect):
                continue
            if t.get('operator', 'Equal') == 'Exists' and t.get('key', '') in ('', key):
                return True
            if t.get('operator', 'Equal') == 'Equal' and t.get('key') == key and t.get('value', '') == (value or ''):
                return True
        return False
    return all(one(t) for t in taints)


def apply_target(m, case):
    s = m['standard']
    defaults = s['caseDefaults']
    kind = case['target']['kind']
    if kind == 'paid':
        # Workloads, the load Job and the fresh COPY Job take the toleration through the run's shared placement; the
        # controller Job and the evidence store through these fields.
        defaults['taint'] = '%s=%s' % (PAID_TAINT_KEY, m['campaign'])
        m['controllerTolerations'] = [{'key': PAID_TAINT_KEY, 'operator': 'Equal', 'value': m['campaign'], 'effect': 'NoSchedule'}]
        return
    binding = defaults['binding']
    for key in ('postgresNode',):
        binding.pop(key, None)
    defaults.pop('nodePool', None)
    m.pop('controllerNodeSelector', None)
    m['nodePools'] = []
    if kind == 'kind':
        return
    t = case['target']
    nodes = t['nodes']
    place = lambda role: nodes[t['placement'][role]]
    m['controllerNodeSelector'] = hostname(place('controller'))
    defaults['nodeName'] = place('loadJob')
    shared, by_workload = prepaid_placement(case)
    binding['placement'] = shared
    binding['placementByWorkload'] = by_workload
    m['target'] = {'kind': 'prepaid', 'nodes': [nodes['big'], nodes['small']], 'providerPools': 'none'}
