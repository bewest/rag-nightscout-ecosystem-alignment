"""Emit one tenant's documents at a time from the campaign's looping generator.

A spec with `deepTemplateClone` makes every deep tenant a clone of its controller kind's template tenant
(looping_history_v2.template_ordinal): the template's documents are generated once per process and emitted for each
clone, which the worker then writes through the write step and the encoder under the clone's own tenant. `seedRoles`
in the request (a rehearsal of one slice) emits no documents for tenants of other roles."""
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
        head = '{"ordinal":%d,"role":%s,"kind":%s,"documents":' % (ordinal, json.dumps(tenant.role), json.dumps(tenant.kind))
        if roles is not None and tenant.role not in roles:
            text = '[]'
        elif tenant.ordinal != ordinal:   # a clone: its template's documents, generated once per process
            text = templates.get(tenant.ordinal)
            if text is None:
                text = templates[tenant.ordinal] = json.dumps(generate(tenant), separators=(',', ':'), allow_nan=False)
        else:
            text = json.dumps(generate(tenant), separators=(',', ':'), allow_nan=False)
        sys.stdout.write(head + text + '}\n')


if __name__ == '__main__':
    main(sys.argv[1])
