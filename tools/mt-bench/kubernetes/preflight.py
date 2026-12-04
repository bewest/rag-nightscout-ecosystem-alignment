"""Every render-time refusal of a capacity campaign, in one offline command.

    python3 -B preflight.py campaign <manifest.json> [--at <epoch|ISO>] [--template DIR] [--tmpdir DIR]
                                     [--store-dir DIR] [--images] [--crane crane]
    python3 -B preflight.py case <prepared-or-collected case directory>
    python3 -B preflight.py prepull <manifest.json> [--case DIR]
    python3 -B preflight.py mirror <manifest.json> --case DIR

`campaign` reads the campaign manifest (and the standard template's environment, for the platform setup
allowance) and reports, per case: the derived work grant against the controller's window and the fixture's
eligibility, the JWT setup window, the viewer sockets per source address against the port range, the evidence
store's volume against the trace and log bounds, and the workstation's TMPDIR and disk. `case` replays the same
refusals against a prepared case directory (or the files of a collected attempt), using the deadlines that case
was actually given, and adds what only a render knows: which images do not come from the campaign's private registry, and whether the grant outside the points holds
the case's own seed (its writes and its verification, from the planned document count: budget.seed). `prepull` renders a DaemonSet that pulls
every image onto the campaign's node pools before the paid window opens. `mirror` lists each image pulled from
outside the private registry with its private target and the `crane copy` command (printed, never run).

Nothing here contacts a cluster. `--images` asks the registries (crane manifest) and is the only network use.
Exit status 0 with no refusal, 4 with any.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import budget

GIB = 1024**3
# The transient SeaweedFS store preallocated two seven-volume collections: a 20 GiB claim had 4.50 GiB free
# before any evidence was written (paid ladder 2026-11-24). `store.preallocationBytes` replaces it.
STORE_PREALLOCATION_BYTES = 16 * GIB


def fixture_history(profile, at, *, restored, fresh_copy):
    """The history a grant's clinical-window bound is judged against: a stored fixture's own, a fresh COPY's
    anchored at the case start on the 5-min grid (the restore anchors no earlier), or none for a case that seeds
    its own. Without it a fresh COPY's window was refused only live, after the restore was paid for (SOAK,
    2026-12-03)."""
    history = profile.get('history')
    if restored:
        return history
    if fresh_copy and isinstance(history, dict):
        alarms = (profile.get('workload') or {}).get('catchupAlarms')
        if alarms is not None:
            # A case with catch-up alarms restores earlier, so they are due before the restore (catchup_alarms.py).
            import catchup_alarms
            return dict(history, anchorUnixMs=catchup_alarms.restore_anchor_ms(alarms, at * 1000))
        return dict(history, anchorUnixMs=int(at // 300) * 300_000)
    return {}


def stamp(value):
    if value is None:
        return datetime.now(timezone.utc).timestamp()
    if isinstance(value, (int, float)):
        return float(value)
    if re.fullmatch(r'\d+(\.\d+)?', value):
        return float(value)
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat().replace('+00:00', 'Z')


def document(path):
    return json.loads(Path(path).read_bytes())


def platform_seconds(template):
    """The standard template's setup allowance (restore, provision, rollout): its grant less its own work."""
    env = document(Path(template) / 'environment.json')
    intent = document(Path(template) / 'intent.json')
    return env['workDeadlineSeconds'] - intent['profile']['phases']['workSeconds']


def registry(reference):
    host = reference.split('/', 1)[0]
    return host if '.' in host or ':' in host else 'docker.io'


def case_profiles(m, case):
    s = m.get('standard', {})
    options = dict(s.get('caseDefaults', {}), **case.get('options', {}))
    first = options.get('profile') or s.get('profile')
    return [first, *options.get('nextPoints', [])] if first else []


def observer_log_bytes(m):
    """The role logs the in-controller observer may keep: one capped file per Pod of each role the binding names
    in roleEnv (case_observer follows only those)."""
    import campaign
    binding = (m.get('standard', {}).get('caseDefaults') or {}).get('binding') or {}
    slices = binding.get('slices') or {}
    target, tenants = binding.get('evaluatorTenantsPerSlice'), m.get('standard', {}).get('profile', {}).get('population', {}).get('provisionedTenants')
    evaluator = slices.get('evaluator') or (max(1, -(-tenants // target)) if target and tenants else 1)
    pods = {'api': binding.get('apiReplicas', 1), 'evaluator': evaluator, 'realtime': slices.get('realtime', 1)}
    followed = sum(pods.get(role, 1) for role in binding.get('roleEnv') or {})
    return followed * m.get('observerLogCapBytes', campaign.OBSERVER_LOG_CAP_BYTES)


def store_check(m, profiles):
    store = m.get('store', {})
    need = budget.evidence_bytes(profiles, attempts=m.get('maxAttempts', 2), observer_bytes=observer_log_bytes(m),
                                 preallocation_bytes=store.get('preallocationBytes', STORE_PREALLOCATION_BYTES))
    declared = store.get('capacityBytes')
    need['declaredBytes'] = declared
    if declared is None:
        need['verdict'] = 'UNMEASURED'   # the claim is made outside the manifest; size it to `gibibytes`
    elif declared < need['bytes']:
        need['refusal'] = {'code': 'K8S_EVIDENCE_STORE_TOO_SMALL', 'declaredBytes': declared, 'neededBytes': need['bytes']}
    return need


def images_check(references, crane='crane', run=subprocess.run):
    rows = []
    for reference in sorted(set(references)):
        try:
            q = run([crane, 'manifest', reference], capture_output=True, timeout=60)
            ok, detail = q.returncode == 0, q.stderr.decode(errors='replace')[-200:].strip()
        except (OSError, subprocess.TimeoutExpired) as error:
            ok, detail = False, type(error).__name__
        rows.append({'image': reference, 'found': ok, **({} if ok else {'detail': detail})})
    return rows


def catchup_inputs(profiles):
    rows = {}
    for profile in profiles:
        inputs = budget.point(profile)['components']['catchup']['from']
        rows[profile['workload'].get('pointId') or 'point'] = inputs or {'verdict': 'NOT_SELECTED'}
    return rows


def campaign(m, *, at=None, template=None, tmpdir=None, store_dir=None, images=False, crane='crane'):
    at = stamp(at)
    s = m.get('standard', {})
    template = template or s.get('template')
    report = {'campaign': m.get('campaign'), 'at': iso(at), 'cases': [], 'refusals': []}
    allowance = platform_seconds(template) if template and Path(template, 'environment.json').is_file() else None
    report['platformSeconds'] = allowance
    restored = (s.get('fixture') or {}).get('action') == 'reuse'
    largest = []
    for case in m.get('cases', []):
        profiles = case_profiles(m, case)
        if not profiles:
            continue
        largest = max(largest, profiles, key=len)
        row = {'case': case.get('name')}
        if allowance is None:
            row['grant'] = {'verdict': 'UNMEASURED', 'code': 'K8S_PREFLIGHT_TEMPLATE_REQUIRED'}
        else:
            # A case with no fixture action seeds its own history inside its grant.
            if 'freshCopy' in s:
                import fresh_copy
                seeded = fresh_copy.grant(fresh_copy.validate(s['freshCopy'], profiles[0],
                                          s.get('namespacePrefix', 'ns-synth-')))
            else:
                seeded = None if (s.get('fixture') or {}).get('action') else budget.seed(profiles[0])
            row['grant'] = plan = budget.grant(profiles, allowance, at=at, window_seconds=m['caseDeadlineSeconds'],
                                               history=fixture_history(profiles[0], at, restored=restored,
                                                                       fresh_copy='freshCopy' in s), seed=seeded)
            for key in ('startsAt', 'workUntil', 'fixtureEligibleThrough', 'loadEntryBy'):
                if key in plan:
                    plan[key] = iso(plan[key])
            report['refusals'] += [dict(refusal, case=row['case']) for refusal in plan['refusals']]
        # The effective catch-up gate per point (catchup_gate.DEFAULTS under the plan's overrides): its 30 s
        # confirmation window, poll and deadline, the input the grant's catch-up component came from.
        row['catchupGate'] = catchup_inputs(profiles)
        sockets = max(budget.point(profile)['sockets'] for profile in profiles)
        # One viewer actor in the controller Pod reaches one edge Service address: one source, one destination.
        row['viewerPorts'] = ports = budget.ports(sockets, 1, 1, m.get('controllerPortRange'))
        if 'refusal' in ports:
            report['refusals'].append(dict(ports['refusal'], case=row['case']))
        report['cases'].append(row)
    if largest:
        report['evidenceStore'] = store = store_check(m, largest)
        if 'refusal' in store:
            report['refusals'].append(store['refusal'])
    need = budget.evidence_bytes(largest, attempts=m.get('maxAttempts', 2))['bytes'] if largest else 0
    tmpdir = tmpdir or os.environ.get('TMPDIR') or '/tmp'
    report['host'] = host = budget.host(tmpdir, need, store_dir, need)
    report['refusals'] += host['refusals']
    references = [m.get('controllerImage')] + [image['reference'] for image in (s.get('images') or {}).values()]
    references = [r for r in references if r]
    report['images'] = {'checked': bool(images), 'references': sorted(set(references))}
    if images:
        report['images']['manifests'] = rows = images_check(references, crane)
        report['refusals'] += [{'code': 'K8S_IMAGE_MANIFEST_MISSING', 'image': row['image']} for row in rows if not row['found']]
    report['verdict'] = 'REFUSED' if report['refusals'] else 'PASS'
    return report


def rendered_images(case):
    text = Path(case, 'render.json').read_text()
    found = set(re.findall(r'"image": ?"([^"]+)"', text))
    run = document(Path(case) / 'native-run-template.json')
    if (run.get('nativeLoad') or {}).get('image'):
        found.add(run['nativeLoad']['image'])
    return sorted(found)


def case(directory, *, port_range=None, window_seconds=None, require_private=False, seed_census_before_load=None):
    """Replay the render-time refusals against a prepared or collected case, at the deadlines it was given."""
    d = Path(directory)
    env = document(d / 'environment.json')
    control = document(d / 'lifecycle-input.json')
    run = document(d / 'native-run-template.json')
    points = control.get('loadPoints')
    profiles = [document(d / 'points' / point / 'intent.json')['profile'] for point in points] if points \
        else [document(d / 'intent.json')['profile']]
    until = stamp(run['deadlines']['workUntil'])
    at = until - env['workDeadlineSeconds']
    fixture = control.get('fixture') or {}
    restored = fixture.get('mode') == 'restore'
    recorded = sum(profile['phases']['workSeconds'] for profile in profiles)
    allowance = env['workDeadlineSeconds'] - recorded
    plan = budget.grant(profiles, allowance, at=at, window_seconds=window_seconds,
                        history=fixture_history(profiles[0], at, restored=restored, fresh_copy='freshCopy' in control))
    # A case that seeds its own history: a storage replay is known by its plan file, any other fresh history
    # by its profile. The seed runs in the grant outside the points, so that allowance must at least hold it.
    if 'freshCopy' in control:
        import fresh_copy
        seeded = fresh_copy.grant(control['freshCopy'])
        if allowance < seeded['seconds']:
            plan['refusals'].append({'code': 'K8S_FRESH_COPY_GRANT_TOO_SHORT',
                                     'givenSeconds': allowance, 'neededSeconds': seeded['seconds']})
        copy_grant, seeded = seeded, None
    else:
        copy_grant = None
        seeded = None if fixture.get('mode') in ('restore', 'seed') else budget.seed(
            profiles[0], writer=budget.SEED_REPLAY_WRITER if (d / 'storage-case.json').is_file() else None,
            census_on_critical_path=seed_census_before_load)
    report = {'case': env.get('runId'), 'refusals': list(plan['refusals']),
              'given': {'startsAt': iso(at), 'workUntil': iso(until), 'workSeconds': env['workDeadlineSeconds'],
                        'pointWorkSeconds': [profile['phases']['workSeconds'] for profile in profiles]},
              'derived': {'workSeconds': plan['workSeconds'], 'workUntil': iso(plan['workUntil']),
                          'points': plan['points']},
              'catchupGate': catchup_inputs(profiles)}
    if copy_grant:
        report['derived']['freshCopy'] = copy_grant
    if seeded:
        report['derived'].update(seed=seeded, neededWorkSeconds=sum(row['seconds'] for row in plan['points']) + seeded['seconds'])
        if allowance < seeded['seconds']:
            report['refusals'].append({'code': 'K8S_SEED_GRANT_TOO_SHORT', 'documents': seeded['documents'],
                                       'givenSeconds': allowance, 'neededSeconds': seeded['seconds'],
                                       'beforeLoadSeconds': seeded['beforeLoadSeconds'],
                                       'basis': 'work grant less the points, against the seed alone'})
    through = plan.get('fixtureEligibleThrough')
    if through is not None:
        # The last point's load entry under the given grant: the given allowance and earlier points, then its own
        # components before load (budget.load_entry with the given point seconds).
        given = [dict(row, seconds=profile['phases']['workSeconds']) for profile, row in zip(profiles, plan['points'])]
        entry = budget.load_entry(given, at + allowance)
        report.update(fixtureEligibleThrough=iso(through), loadEntryBy=iso(max(entry, plan['loadEntryBy'])))
        if entry > through and not any(r['code'] == 'K8S_GRANT_AFTER_FIXTURE_ELIGIBILITY' for r in report['refusals']):
            report['refusals'].append({'code': 'K8S_GRANT_AFTER_FIXTURE_ELIGIBILITY',
                                       'loadEntryAfterEligibilitySeconds': round(entry - through, 3), 'basis': 'given grant'})
    for profile, row in zip(profiles, plan['points']):
        if profile['phases']['workSeconds'] < row['seconds']:
            report['refusals'].append({'code': 'K8S_POINT_GRANT_TOO_SHORT', 'pointId': row['pointId'],
                                       'givenSeconds': profile['phases']['workSeconds'], 'neededSeconds': row['seconds']})
    sockets = max(row['sockets'] for row in plan['points'])
    report['viewerPorts'] = ports = budget.ports(sockets, 1, 1, port_range)
    if 'refusal' in ports:
        report['refusals'].append(ports['refusal'])
    private = registry(control['candidate']['app'])
    images = rendered_images(d)
    report['images'] = {'privateRegistry': private, 'references': images,
                        'outsidePrivateRegistry': [image for image in images if registry(image) != private]}
    if require_private:
        # After mirroring: nothing in the render may still be pulled from a public registry.
        report['refusals'] += [{'code': 'K8S_IMAGE_OUTSIDE_PRIVATE_REGISTRY', 'image': image}
                               for image in report['images']['outsidePrivateRegistry']]
    report['verdict'] = 'REFUSED' if report['refusals'] else 'PASS'
    return report


# Where each public image is named, so a mirrored reference can replace it: deploy binding inputs
# (nightscout.libsonnet images.*, lab-metrics.libsonnet labMetrics.images.*) and the template's native load Job.
MIRROR_INPUTS = {'hashicorp/vault': 'binding images.vault', 'nginx': 'binding images.nginx',
                 'prom/prometheus': 'binding labMetrics.images.prometheus',
                 'quay.io/prometheuscommunity/postgres-exporter': 'binding labMetrics.images.postgresExporter',
                 'grafana/k6': 'template native-run-template.json nativeLoad.image'}


def mirror(m, images):
    """Every image the case pulls from outside the campaign's private registry, the private reference that
    would replace it (the same digest, repository mirror-<name>) and the copy command. Copying is a
    registry push: this prints the command and runs nothing."""
    private = m['standard']['images']['app']['reference']
    base = private.split('@', 1)[0].rsplit('/', 1)[0]
    rows = []
    for image in sorted(set(images)):
        if registry(image) == registry(private):
            continue
        name, _, digest = image.partition('@')
        if not digest.startswith('sha256:'):
            raise budget.Refused('K8S_MIRROR_IMAGE_DIGEST_REQUIRED')
        target = base + '/mirror-' + name.replace('.', '-').replace('/', '-')
        rows.append({'source': image, 'target': target + '@' + digest, 'input': MIRROR_INPUTS.get(name, 'UNKNOWN'),
                     'command': 'crane copy %s %s:%s' % (image, target, digest.split(':', 1)[1][:12])})
    return {'privateRegistry': registry(private), 'images': rows,
            'note': 'crane copy keeps the manifest digest; set each input to its target, then run the preflight '
                    'with --images and apply the prepull DaemonSet'}


def prepull(m, images=()):
    """A DaemonSet that pulls every image onto the campaign's node pools, to apply before the paid window."""
    s = m.get('standard', {})
    references = sorted({m['controllerImage'], *[image['reference'] for image in (s.get('images') or {}).values()], *images})
    name = 'prepull-' + m['campaign']
    labels = {'app.kubernetes.io/name': name}
    pools = m.get('nodePools') or []
    spec = {'tolerations': [{'operator': 'Exists'}],
            'initContainers': [{'name': 'image-%d' % i, 'image': reference, 'imagePullPolicy': 'IfNotPresent',
                                'command': ['sh', '-c', 'exit 0'],
                                'resources': {'requests': {'cpu': '1m', 'memory': '8Mi'}}}
                               for i, reference in enumerate(references)],
            'containers': [{'name': 'held', 'image': m['controllerImage'], 'imagePullPolicy': 'IfNotPresent',
                            'command': ['sleep', 'infinity'], 'resources': {'requests': {'cpu': '1m', 'memory': '8Mi'}}}]}
    if m.get('pullSecret'):
        spec['imagePullSecrets'] = [{'name': m['pullSecret']}]
    if pools:
        spec['affinity'] = {'nodeAffinity': {'requiredDuringSchedulingIgnoredDuringExecution': {'nodeSelectorTerms': [
            {'matchExpressions': [{'key': 'doks.digitalocean.com/node-pool', 'operator': 'In', 'values': pools}]}]}}}
    return {'apiVersion': 'apps/v1', 'kind': 'DaemonSet', 'metadata': {'name': name, 'namespace': 'bench-control', 'labels': labels},
            'spec': {'selector': {'matchLabels': labels}, 'template': {'metadata': {'labels': labels}, 'spec': spec}}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='action', required=True)
    a = s.add_parser('campaign'); a.add_argument('manifest', type=Path); a.add_argument('--at'); a.add_argument('--template')
    a.add_argument('--tmpdir'); a.add_argument('--store-dir'); a.add_argument('--images', action='store_true'); a.add_argument('--crane', default='crane')
    a = s.add_parser('case'); a.add_argument('directory', type=Path); a.add_argument('--port-range', type=int, nargs=2)
    a.add_argument('--window-seconds', type=int)
    a.add_argument('--require-private-images', action='store_true', help='refuse an image outside the private registry')
    a.add_argument('--seed-census-before-load', action='store_true',
                   help='replay a storage case as run before 2026-11-25, when its census of every row preceded the load')
    a = s.add_parser('prepull'); a.add_argument('manifest', type=Path); a.add_argument('--case', type=Path)
    a = s.add_parser('mirror'); a.add_argument('manifest', type=Path); a.add_argument('--case', type=Path, required=True)
    a = p.parse_args(argv)
    if a.action == 'campaign':
        report = campaign(document(a.manifest), at=a.at, template=a.template, tmpdir=a.tmpdir, store_dir=a.store_dir,
                          images=a.images, crane=a.crane)
    elif a.action == 'case':
        report = case(a.directory, port_range=a.port_range, window_seconds=a.window_seconds,
                      require_private=a.require_private_images,
                      seed_census_before_load=True if a.seed_census_before_load else None)
    elif a.action == 'mirror':
        print(json.dumps(mirror(document(a.manifest), rendered_images(a.case)), indent=1, sort_keys=True))
        return 0
    else:
        print(json.dumps(prepull(document(a.manifest), rendered_images(a.case) if a.case else ()), indent=1, sort_keys=True))
        return 0
    print(json.dumps(report, indent=1, sort_keys=True))
    return 4 if report['refusals'] else 0


if __name__ == '__main__':
    sys.exit(main())
