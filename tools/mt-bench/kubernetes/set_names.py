"""Workload and Pod names of a role, read from the render (deploy A1, `bc728f0`: the sliced sets are named per K).

Since deploy A1 the evaluator and realtime StatefulSets are `evaluator-k<K>` / `realtime-k<K>` and carry the label
`nightscout.org/slices: "<K>"` on the set, its selector and its Pod template; every other serving workload keeps its
name. The harness never spells a set name: it finds the one Deployment or StatefulSet whose Pod template carries
`app.kubernetes.io/component: <role>` and, for a sliced role, checks that the set's slices label equals the rendered K.
A pre-A1 render (no slices label, set named for the role) resolves the same way. Pod names are `<set>-<ordinal>`.
Pure functions; no Kubernetes calls.
"""
COMPONENT = 'app.kubernetes.io/component'
SLICES = 'nightscout.org/slices'
SERVING = ('Deployment', 'StatefulSet')


class Mismatch(ValueError):
    pass


def manifests(value):
    if isinstance(value, list):
        return [x for item in value for x in manifests(item)]
    if isinstance(value, dict) and value.get('kind') == 'List':
        return manifests(value['items'])
    if isinstance(value, dict) and 'apiVersion' in value and 'kind' in value:
        return [value]
    if isinstance(value, dict):
        return [x for item in value.values() for x in manifests(item)]
    return []


def template_labels(obj):
    return ((((obj.get('spec') or {}).get('template') or {}).get('metadata') or {}).get('labels') or {})


def role_objects(objs, role):
    """The rendered Deployments and StatefulSets whose Pod template is labelled component=ROLE."""
    return [o for o in manifests(objs) if o.get('kind') in SERVING and template_labels(o).get(COMPONENT) == role]


def role_object(objs, role, k=None):
    """The one serving workload of ROLE; K (the rendered slices of a sliced role) is checked against the slices label
    on the set, its selector and its Pod template when the render carries it."""
    found = role_objects(objs, role)
    if len(found) != 1:
        raise Mismatch('ROLE_SET_%s:%s:%d' % ('ABSENT' if not found else 'AMBIGUOUS', role, len(found)))
    obj = found[0]
    if k is not None:
        labels = [(obj['metadata'].get('labels') or {}).get(SLICES),
                  ((obj['spec'].get('selector') or {}).get('matchLabels') or {}).get(SLICES),
                  template_labels(obj).get(SLICES)]
        if any(v is not None for v in labels) and labels != [str(k)] * 3:
            raise Mismatch('ROLE_SET_SLICES:%s:%s!=%s' % (role, labels, k))
    return obj


def role_workload(objs, role, k=None):
    """`Kind/name` of ROLE's workload in the render."""
    obj = role_object(objs, role, k)
    return '%s/%s' % (obj['kind'], obj['metadata']['name'])


def inventory_workload(inventory, role):
    """`Kind/name` of ROLE's Deployment or StatefulSet in the render inventory (by its `component`)."""
    found = sorted(name for name, w in (inventory.get('workloads') or {}).items()
                   if w.get('component') == role and w.get('kind') in SERVING)
    if len(found) != 1:
        raise Mismatch('ROLE_SET_%s:%s:%d' % ('ABSENT' if not found else 'AMBIGUOUS', role, len(found)))
    return '%s/%s' % (inventory['workloads'][found[0]]['kind'], found[0])


def pod_name(workload, ordinal):
    """The StatefulSet Pod name for ORDINAL of WORKLOAD (`Kind/name` or a bare set name)."""
    return '%s-%d' % (workload.split('/', 1)[-1], ordinal)


def ordinal(pod, workload=None):
    """The StatefulSet ordinal of POD, or None; with WORKLOAD, only when POD belongs to that set."""
    head, _, tail = pod.rpartition('-')
    if not tail.isdigit() or (workload is not None and head != workload.split('/', 1)[-1]):
        return None
    return int(tail)
