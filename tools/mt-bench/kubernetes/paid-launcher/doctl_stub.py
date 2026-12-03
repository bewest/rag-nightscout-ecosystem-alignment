"""The provider for a smoke lane (paid_launcher.py smoke, no spend): answers the launcher's read calls with an empty
provider and refuses every other call. Every call is logged to doctl-stub.log beside it."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
C = json.loads((D / 'admission.json').read_text())
args = [a for a in sys.argv[1:] if a not in ('-o', 'json')]
with (D / 'doctl-stub.log').open('a') as log:
    print(datetime.now(timezone.utc).isoformat(), json.dumps(sys.argv[1:]), file=log)
if args[:4] == ['kubernetes', 'cluster', 'node-pool', 'list'] or args[:3] in (
        ['compute', 'volume', 'list'], ['compute', 'snapshot', 'list'], ['compute', 'droplet', 'list']):
    print('[]')
elif args[:3] == ['compute', 'size', 'list']:
    print(json.dumps([{'slug': C[shape], 'price_hourly': C[rate], 'regions': ['sfo2']}
                      for shape, rate in (('appShape', 'appHourlyUsd'), ('pgShape', 'pgHourlyUsd'))]))
else:
    print('DOCTL_STUB_REFUSED: ' + ' '.join(sys.argv[1:]), file=sys.stderr)
    sys.exit(3)
