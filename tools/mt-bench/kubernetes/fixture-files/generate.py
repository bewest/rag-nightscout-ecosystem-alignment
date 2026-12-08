"""Emit one tenant's documents at a time from the campaign's looping generator.

A spec with `deepTemplateClone` makes every deep tenant a clone of its controller kind's template tenant
(looping_history_v2.templates): the template's documents are generated once per process and emitted for each
clone, which the worker then writes through the write step and the encoder under the clone's own tenant. `seedRoles`
in the request (a rehearsal of one slice) emits no documents for tenants of other roles. Each tenant is one or more
lines `{ordinal, role, kind, part, final, documents}` of at most PART documents."""
import json
import sys

import looping_history_v2 as history


def main(domain):
    generate = {'entries': history.entries, 'devicestatus': history.devicestatus,
                'treatments': history.treatments, 'profile': history.profiles}[domain]
    request = json.load(sys.stdin)
    spec, tenants = request['spec'], request['tenants']
    history.validate(spec)
    make = history.tenant_factory(spec, tenants)
    roles = request.get('seedRoles')
    start, stride = request.get('shard', [0, 1])
    if not 0 <= start < stride:
        raise ValueError('Invalid generator shard')
    templates = {}
    for ordinal in range(start, tenants - spec.get('unseededTailTenants', 0), stride):
        tenant = make(ordinal)
        if roles is not None and tenant.role not in roles:
            parts = ['[]']
        elif tenant.role == 'deep' and tenant.spec.get('deepTemplateClone'):   # the template's documents, generated once
            parts = templates.get(tenant.ordinal)
            if parts is None:
                parts = templates[tenant.ordinal] = encode(generate(tenant))
        else:
            parts = encode(generate(tenant))
        for part, text in enumerate(parts):
            sys.stdout.write('{"ordinal":%d,"role":%s,"kind":%s,"part":%d,"final":%s,"documents":%s}\n' % (
                ordinal, json.dumps(tenant.role), json.dumps(tenant.kind), part, json.dumps(part == len(parts) - 1), text))


# One output line per PART documents: a 365-day tenant's device status is about 0.8 GB of JSON, above the longest string
# the worker's runtime can hold, so a tenant is written in parts; the worker writes the parts as one tenant.
PART = 20000


def encode(documents):
    return [json.dumps(documents[i:i + PART], separators=(',', ':'), allow_nan=False)
            for i in range(0, len(documents), PART)] or ['[]']


if __name__ == '__main__':
    main(sys.argv[1])
