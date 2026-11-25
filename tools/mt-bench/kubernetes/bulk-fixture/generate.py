"""Emit one tenant's documents at a time from the campaign's looping generator."""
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
    start, stride = request.get('shard', [0, 1])
    if not 0 <= start < stride:
        raise ValueError('Invalid generator shard')
    for ordinal in range(start, tenants - spec.get('unseededTailTenants', 0), stride):
        tenant = make(ordinal)
        print(json.dumps({'ordinal': ordinal, 'role': tenant.role, 'kind': tenant.kind,
                          'documents': generate(tenant)}, separators=(',', ':'), allow_nan=False))


if __name__ == '__main__':
    main(sys.argv[1])
