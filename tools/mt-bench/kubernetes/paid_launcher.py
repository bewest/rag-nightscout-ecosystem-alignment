#!/usr/bin/env python3
"""The paid launcher's single input is a case file (case_file.py). Its admission, controller digest and pins come from
that file and its render; nothing is read from an earlier attempt.

  paid_launcher.py prepare CASE LANE [--controller-image REF|sha256:DIGEST]
      render the case into LANE/render, write LANE/admission.json and LANE/case.json, copy the launcher scripts
      (paid-launcher/) into LANE. Offline; creates only files under LANE.
  paid_launcher.py dry CASE LANE [--controller-image ...] [--admission FILE]
      prepare, then run every offline admission check the live run makes first, and compare the local controller image's
      core and deploy labels with the case's commits. FILE, if given, is checked against the
      case instead of the derived admission (a prior attempt's admission is refused).
  paid_launcher.py resume LANE
      re-attach to an armed, applied run after the launcher was killed, lost its network or the workstation rebooted:
      wait for the controller, collect, close and score. Idempotent; it creates no pool and applies nothing again. The
      launcher holds no store forward during the load, so it may be stopped (SIGTERM, SIGHUP, SIGKILL) any time after
      apply; the pools stay bounded by the retire and hard-stop timers.
  paid_launcher.py launch CASE LANE --cutoff ISO [--controller-image ...]
      prepare, then exec LANE/run.py. Calls the provider and creates cluster objects: the live phase only.
  paid_launcher.py smoke PREPAID_CASE LANE --context C --port P --cutoff ISO
      test entry, no spend: the launcher's post-arming path (run.py --smoke; then `resume` as above) on a prepaid
      target, with the provider replaced by doctl_stub.py (lists empty, create and delete refused). Creates cluster
      objects in the case's own namespaces and two systemd user timers; never a pool, droplet or volume by the provider.

A refusal exits 2 and prints its code on stderr.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined'), str(HERE / 'paid-launcher')]

import case_file
import evidence_bucket
import registry_env

SCRIPTS = ('fleet.py', 'launch_case.py', 'run.py', 'close_resources.py', 'fit.py', 'observe-case.py', 'verify-close.py',
           'case_checks.py', 'prepull-template.json', 'store.yaml')


class Refused(ValueError):
    pass


def refuse(ok, code):
    if not ok:
        raise Refused(code)


def controller_reference(value):
    """A full registry reference, or a bare sha256 digest of the controller image in the lab registry."""
    try:
        registry = registry_env.controller_prefix()
    except registry_env.RegistryUnset as error:
        raise Refused(str(error))
    if value and value.startswith('sha256:'):
        value = registry + value
    refuse(value and value.startswith(registry) and case_file.DIGEST.fullmatch(value.split('@', 1)[1]), 'CONTROLLER_IMAGE_REFERENCE')
    return value


def load_case(path, controller=None):
    """The case file with its controller image applied. A case that names one must agree with the argument."""
    refuse(Path(path).is_file(), 'CASE_MISSING')
    case = case_file.load(path)
    refuse(case['target']['kind'] == 'paid', 'CASE_NOT_PAID')
    pinned = case['pins']['controllerImage']
    given = controller_reference(controller) if controller else None
    refuse(pinned or given, 'CONTROLLER_IMAGE_REQUIRED')
    refuse(not (pinned and given and pinned != given), 'CONTROLLER_DIGEST_MISMATCH')
    return dict(case, pins=dict(case['pins'], controllerImage=pinned or given))


# The labels controller-image/build.sh sets from --core and --deploy (the application images' pair).
PIN_LABELS = {'core': 'org.opencontainers.image.revision', 'deploy': 'org.nightscout.deploy.revision'}


def image_labels(reference):
    """The local controller image's labels (docker image inspect: no container, no pull), or {} when it is not here."""
    done = subprocess.run(['docker', 'image', 'inspect', '--format', '{{json .Config.Labels}}', reference],
                          capture_output=True, text=True, timeout=60)
    return (json.loads(done.stdout) or {}) if done.returncode == 0 else {}


def check_controller_pins(case, labels=image_labels):
    """The controller is selected by its commits: its labels must name the case's core and deploy commits. An image built
    for other commits (or before the labels) passes every other offline check and fails on the fleet."""
    found = labels(case['pins']['controllerImage'])
    for part, label in PIN_LABELS.items():
        refuse(found.get(label) == case['pins'][part]['commit'], 'CONTROLLER_PINS_MISMATCH:' + part)


def admission(case, manifest, harness=HERE):
    """The launcher's admission, derived from the case file and its rendered manifest."""
    launch, campaign = case['launch'], case['campaign']
    external = evidence_bucket.is_external(manifest)
    pools = manifest['nodePools']
    refuse(pools == [campaign + '-app', campaign + '-pg'], 'ADMISSION_NODE_POOLS')
    refuse(manifest['campaign'] == campaign and manifest['controllerImage'] == case['pins']['controllerImage'],
           'ADMISSION_MANIFEST_MISMATCH')
    return {'campaign': campaign, 'caseName': case['caseName'], 'namespacePrefix': 'ns-synth-',
            'ownerLabel': launch['ownerLabel'], 'context': launch['context'],
            'appPool': pools[0], 'pgPool': pools[1], 'pgTaint': launch['pgTaint'],
            'paidTaint': case_file.paid_taint(campaign),
            'storeNamespace': None if external else campaign + '-store', 'storeEndpoint': manifest['store']['endpoint'],
            'storeBucket': manifest['store']['bucket'], 'storeCapacityGiB': launch.get('storeCapacityGiB'),
            'storeExternal': store_external(manifest),
            'pullSecret': manifest['pullSecret'], 'ceilingUsd': launch['ceilingUsd'],
            'appHourlyUsd': launch['appHourlyUsd'], 'pgHourlyUsd': launch['pgHourlyUsd'],
            'appCount': launch['appCount'], 'pgCount': launch['pgCount'],
            'appShape': launch['appShape'], 'pgShape': launch['pgShape'], 'port': launch['port'],
            'controllerImage': manifest['controllerImage'], 'nodeLoss': case.get('nodeLoss'),
            'pins': {'core': case['pins']['core']['commit'], 'deploy': case['pins']['deploy']['commit']},
            'harness': str(harness)}


def store_external(manifest):
    """The admission's external-bucket block (evidence_bucket.py): signing region and addressing; None for the
    in-cluster store (whose admission is unchanged)."""
    store = manifest['store']
    return ({'region': store['region'], 'addressing': store['addressing'], 'provider': store['provider']}
            if evidence_bucket.is_external(manifest) else None)


def check_admission(given, case, manifest, harness=HERE):
    """Refuse an admission that is not the one this case file derives (another attempt's, a stale controller, a
    changed pool or store)."""
    want = admission(case, manifest, harness)
    for key in sorted(set(want) | set(given)):
        refuse(given.get(key) == want.get(key), 'ADMISSION_MISMATCH:' + key)


def check_case(out, manifest, adm):
    """The checks run.py makes before it touches a provider."""
    import case_checks
    report = json.loads((Path(out) / 'verify.json').read_bytes())
    case = case_checks.selected(manifest, adm['caseName'])
    case_checks.check_render(case, report)
    refuse(report['mode'] == 'fresh-copy' and report['controller'] == manifest['controllerImage'] == adm['controllerImage'],
           'CONTROLLER_DIGEST_MISMATCH')
    expected = manifest['standard']['profile']['referencePins']
    refuse(all(expected[k] == adm['pins'][k] for k in ('core', 'deploy')), 'PINS_MISMATCH')
    refuse(manifest['campaign'] == adm['campaign'] and manifest['nodePools'] == [adm['appPool'], adm['pgPool']], 'ADMISSION_NODE_POOLS')
    refuse(manifest['store']['endpoint'] == adm['storeEndpoint'] and manifest['store']['bucket'] == adm['storeBucket'], 'ADMISSION_STORE')
    refuse(manifest['maxAttempts'] == 1 and manifest['caseDeadlineSeconds'] == report['caseDeadlineSeconds']
           and report['builder'] == manifest['standard']['freshCopy']['image'], 'CASE_DEADLINE_OR_BUILDER')
    return case


def prepare(case_path, lane, controller=None):
    import rehearse
    case = load_case(case_path, controller)
    lane = Path(lane)
    lane.mkdir(mode=0o700, parents=True, exist_ok=True)
    refuse(not (lane / 'armed.json').exists() and not (lane / 'admission.json').exists(), 'LANE_NOT_FRESH')
    manifest = rehearse.render(case, lane / 'render')
    adm = admission(case, manifest)
    for name in SCRIPTS:
        shutil.copyfile(HERE / 'paid-launcher' / name, lane / name)
    (lane / 'admission.json').write_text(json.dumps(adm, indent=2) + '\n')
    (lane / 'case.json').write_text(json.dumps(case, indent=2) + '\n')
    return case, manifest, adm


def smoke_admission(case, manifest, context, port, harness=HERE):
    """The admission of a smoke lane: the paid admission's keys for a prepaid case, its pools named but never created
    (count 0, rate 0), and `smoke` naming the doctl stub, the store node and the pull-secret source."""
    t, campaign = case['target'], case['campaign']
    refuse(t['kind'] == 'prepaid' and manifest['nodePools'] == [] and manifest['campaign'] == campaign, 'SMOKE_NEEDS_A_PREPAID_CASE')
    external = evidence_bucket.is_external(manifest)
    refuse(external or t['storeNamespace'] == campaign + '-store', 'SMOKE_STORE_NAMESPACE')
    return {'campaign': campaign, 'caseName': case['caseName'], 'namespacePrefix': 'ns-synth-',
            'ownerLabel': campaign + '-smoke', 'context': context,
            'appPool': campaign + '-app', 'pgPool': campaign + '-pg', 'pgTaint': 'none=none:NoSchedule',
            'paidTaint': case_file.paid_taint(campaign),
            'storeNamespace': t.get('storeNamespace'), 'storeEndpoint': manifest['store']['endpoint'],
            'storeBucket': manifest['store']['bucket'],
            'storeCapacityGiB': None if external else (case.get('store') or {}).get('capacityGiB', 32),
            'storeExternal': store_external(manifest),
            'pullSecret': manifest['pullSecret'], 'ceilingUsd': 1.5,
            'appHourlyUsd': 0.0, 'pgHourlyUsd': 0.0, 'appCount': 0, 'pgCount': 0,
            'appShape': 'smoke-none', 'pgShape': 'smoke-none', 'port': port,
            'controllerImage': manifest['controllerImage'], 'nodeLoss': None,
            'pins': {'core': case['pins']['core']['commit'], 'deploy': case['pins']['deploy']['commit']},
            'harness': str(harness),
            'smoke': {'doctl': [sys.executable, '-B', str(Path(case['_lane']) / 'doctl_stub.py')],
                      'storeNode': None if external else t['nodes'][t['placement']['store']],
                      'pullSecretSource': t['pullSecretSource']}}


def prepare_smoke(case_path, lane, context, port):
    import rehearse
    refuse(Path(case_path).is_file(), 'CASE_MISSING')
    case = case_file.load(case_path)
    refuse(case['target']['kind'] == 'prepaid', 'SMOKE_NEEDS_A_PREPAID_CASE')
    refuse(port != 18426, 'SMOKE_PORT_IS_THE_PAID_PORT')
    lane = Path(lane)
    lane.mkdir(mode=0o700, parents=True, exist_ok=True)
    refuse(not (lane / 'armed.json').exists() and not (lane / 'admission.json').exists(), 'LANE_NOT_FRESH')
    manifest = rehearse.render(case, lane / 'render')
    adm = smoke_admission(dict(case, _lane=str(lane.resolve())), manifest, context, port)
    for name in SCRIPTS + ('doctl_stub.py',):
        shutil.copyfile(HERE / 'paid-launcher' / name, lane / name)
    (lane / 'admission.json').write_text(json.dumps(adm, indent=2) + '\n')
    (lane / 'case.json').write_text(json.dumps(case, indent=2) + '\n')
    return adm


def dry(case_path, lane, controller=None, admission_file=None, labels=image_labels):
    case, manifest, adm = prepare(case_path, lane, controller)
    if admission_file:
        check_admission(json.loads(Path(admission_file).read_bytes()), case, manifest)
    check_admission(json.loads((Path(lane) / 'admission.json').read_bytes()), case, manifest)
    check_case(Path(lane) / 'render', manifest, adm)
    check_controller_pins(case, labels)
    result = {'verdict': 'ACCEPT', 'campaign': adm['campaign'], 'controllerImage': adm['controllerImage'],
              'pools': [adm['appPool'], adm['pgPool']], 'caseDeadlineSeconds': manifest['caseDeadlineSeconds']}
    if adm.get('nodeLoss') and not adm['nodeLoss'].get('snapshot'):
        result['launchRefusedUntil'] = 'NODE_LOSS_SNAPSHOT_UNSET: nodeLoss.snapshot names the capacity run snapshot'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='action', required=True)
    for name in ('prepare', 'dry', 'launch'):
        p = sub.add_parser(name)
        p.add_argument('case')
        p.add_argument('lane')
        p.add_argument('--controller-image')
        if name == 'dry':
            p.add_argument('--admission')
        if name == 'launch':
            p.add_argument('--cutoff', required=True)
    sub.add_parser('resume').add_argument('lane')
    p = sub.add_parser('smoke')
    p.add_argument('case')
    p.add_argument('lane')
    for flag in ('--context', '--cutoff'):
        p.add_argument(flag, required=True)
    p.add_argument('--port', type=int, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == 'resume':
            # An armed, applied run whose launcher was killed or whose workstation rebooted: the lane is already prepared,
            # so nothing is rendered again; run.py waits for the controller and collects (idempotent).
            lane = Path(args.lane)
            refuse((lane / 'armed.json').is_file() and (lane / 'apply.log').is_file(), 'RESUME_RUN_NOT_APPLIED')
            os.execv(sys.executable, [sys.executable, '-B', str(lane / 'run.py'), '--output', str(lane / 'render'), '--resume'])
        elif args.action == 'smoke':
            prepare_smoke(args.case, args.lane, args.context, args.port)
            lane = Path(args.lane)
            os.execv(sys.executable, [sys.executable, '-B', str(lane / 'run.py'), '--output', str(lane / 'render'),
                                      '--cutoff', args.cutoff, '--smoke'])
        elif args.action == 'prepare':
            prepare(args.case, args.lane, args.controller_image)
            print(json.dumps({'lane': args.lane}))
        elif args.action == 'dry':
            print(json.dumps(dry(args.case, args.lane, args.controller_image, args.admission)))
        else:
            loss = load_case(args.case, args.controller_image).get('nodeLoss')
            refuse(not loss or loss.get('snapshot'), 'NODE_LOSS_SNAPSHOT_UNSET')
            _, _, adm = prepare(args.case, args.lane, args.controller_image)
            lane = Path(args.lane)
            check_case(lane / 'render', json.loads((lane / 'render/campaign.json').read_bytes()), adm)
            check_controller_pins(json.loads((lane / 'case.json').read_bytes()))
            os.execv(sys.executable, [sys.executable, '-B', str(lane / 'run.py'), '--output', str(lane / 'render'),
                                      '--cutoff', args.cutoff])
    except (Refused, case_file.CaseError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
