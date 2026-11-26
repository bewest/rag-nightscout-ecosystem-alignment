"""Keep why a builder or primer Pod ended: `kubectl logs --previous` and `lastState.terminated` for a restart, the
final `state.terminated` and log for a Pod that died once and is then deleted. It reuses case_observer's capture
(`exits` for restarts, `finals` for a final non-zero exit), so the evidence has one shape: `<directory>/exits/exits.json`
plus the log files. Never raises: a failed read is recorded, because it runs on failure paths."""
import json
from pathlib import Path
import subprocess

import case_observer as observer


def caller(kubectl):
    """`kubectl` is the argv prefix, e.g. ['kubectl', '--context', c, '-n', ns]; the result has case_observer's signature."""
    def call(*args, timeout=12):
        return subprocess.run([*kubectl, '--request-timeout=8s', *args], capture_output=True, text=True,
                              check=True, timeout=timeout).stdout
    return call


def pods(call, *, job=None, names=()):
    """The Job's Pods (by job-name) and any named Pods; an unreadable listing is returned as an error, not raised."""
    found, errors = {}, []
    queries = ([('-l', 'job-name=' + job)] if job else []) + [(name,) for name in names]
    for query in queries:
        try:
            if query[0] == '-l':
                items = json.loads(call('get', 'pods', *query, '-o', 'json'))['items']
            else:
                items = [json.loads(call('get', 'pod', query[0], '-o', 'json'))]
        except (subprocess.SubprocessError, OSError, ValueError, KeyError) as error:
            errors.append({'query': ' '.join(query), 'error': type(error).__name__})
            continue
        for pod in items:
            found[pod['metadata'].get('uid') or pod['metadata']['name']] = pod
    return list(found.values()), errors


def capture(kubectl, directory, *, job=None, names=(), state=None):
    """Record the exits of the Job's Pods and the named Pods under `directory/exits`. Call it before the Pods are
    deleted (a Job's Pod goes with the Job). Returns the rows; a second call with the same `state` adds only new exits."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    state = state if state is not None else {}
    state.setdefault('out', directory)
    call = caller(kubectl)
    found, errors = pods(call, job=job, names=names)
    try:
        observer.exits(None, call, state, found)
        observer.finals(call, state, found)
    except (OSError, ValueError) as error:
        errors.append({'query': 'capture', 'error': type(error).__name__})
    if errors:
        observer.write_json(directory/'exit-capture-errors.json', errors)
    return state.get('exits', [])
