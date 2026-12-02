#!/usr/bin/env python3
"""Storage projection: PostgreSQL bytes at rest over months, validation against measured restores, and the proposed
volume rule. Inputs are data (inputs/storage.yaml, every value labelled); nothing here is a gate (C5(2), C5(6)).

    python3 storage.py [--tenants 1000,3000] [--months 1,6,12] [--paid-loaded BYTES] [--json]

Bytes at rest for N tenants after m months, with migrated history of shape s (share f carrying y years):
    P = N x (fixed + hot)                                  per-tenant constants (hot device-status rows, profile, labels)
      + N x d(m) x g x (1 + dead)                          growth: d(m) = m x 30.44 tenant-days
      + N x f x 365.25 y x g x (1 + dead)                  migrated history (sealed device status, entries, treatments rows)
      + premade x empty partition                          constant
    g = mean over the mix of entries/day x B_e + treatments/day x B_t + sealed bytes/day (kind-scaled)
Volume rule (proposed): V = roundup_10GiB(max(P12 + walMargin x WAL peak, (P0 + walMargin x WAL peak) / A));
growth alert at A x V (A = alertFraction), which leaves (1 - A) x V of growth after it fires.
"""
import argparse, json, math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
GiB = 2 ** 30


def v(x):
    x = x['value'] if isinstance(x, dict) and 'value' in x else x
    return {k: float(y) for k, y in x.items()} if isinstance(x, dict) and all(not isinstance(y, dict) for y in x.values()) else (float(x) if isinstance(x, (int, float, str)) else x)


def load(path=ROOT / 'inputs' / 'storage.yaml'):
    return yaml.safe_load(Path(path).read_text())['storage']


def per_day(s, b=None):
    """Mean bytes per tenant-day by collection over the mix (growth terms, before the dead-space allowance)."""
    m, b = s['mix'], (b or s['bytes'])
    sh, e, t, ds, kb = (v(m[k]) for k in ('shares', 'entriesPerDay', 'treatmentsPerDay', 'devicestatusPerDay', 'dsKBPerCycle'))
    tot = sum(sh.values())
    w = {k: sh[k] / tot for k in sh}
    out = {
        'entries': sum(w[k] * e[k] for k in w) * v(b['entriesPerRow']),
        'treatments': sum(w[k] * t[k] for k in w) * v(b['treatmentsPerRow']),
        'sealed': sum(w[k] * kb[k] for k in w) * v(b['sealedPerKBCycle']),
    }
    hot_rows_per_day = sum(w[k] * ds[k] for k in w)
    return out, hot_rows_per_day


def per_tenant(s):
    g, hot_rows = per_day(s)
    lay, b = s['layout'], s['bytes']
    dead = v(lay['deadSpaceAllowance'])
    return {
        'growthPerTenantDay': sum(g.values()) * (1 + dead),
        'growthSplit': g,
        'hotPerTenant': hot_rows * v(b['hotPerRow']) * v(lay['hotDaysMax']),
        'hotPerTenantMean': hot_rows * v(b['hotPerRow']) * v(lay['hotDaysMean']),
        'fixedPerTenant': v(b['perTenantFixed']),
        'dead': dead,
    }


def project(s, tenants, months, shape):
    pt, lay = per_tenant(s), s['layout']
    hist = s['history']['shapes']['value'][shape]
    days = months * v(lay['daysPerMonth'])
    const = v(lay['premadePartitions']) * v(s['bytes']['emptyPartition'])
    parts = {
        'perTenantConstant': tenants * (pt['fixedPerTenant'] + pt['hotPerTenant']),
        'growth': tenants * days * pt['growthPerTenantDay'],
        'migrated': tenants * hist['share'] * hist['years'] * 365.25 * pt['growthPerTenantDay'],
        'partitions': const,
    }
    return sum(parts.values()), parts


def volume(s, p12, p0):
    """V = roundup(max(P12 + m x WAL, (P0 + m x WAL) / A)): holds 12 months of growth plus the WAL a restore or a
    bulk load keeps, and does not start above the alert threshold when migrated history lands at once."""
    r = s['rule']
    wal = v(s['wal']['measuredPeakGB']) * 1e9 * v(r['walMargin'])
    step, a = v(r['roundGiB']) * GiB, v(r['alertFraction'])
    vol = math.ceil(max(p12 + wal, (p0 + wal) / a) / step) * step
    return vol, vol * a


def months_to(s, tenants, shape, target):
    """Months until bytes at rest reach `target` (growth is linear in days)."""
    pt = per_tenant(s)
    p0, _ = project(s, tenants, 0, shape)
    return (target - p0) / (tenants * pt['growthPerTenantDay'] * v(s['layout']['daysPerMonth']))


# ---------------------------------------------------------------- validation
def predict_fixture(s, rows, *, v0=False, sealed_per_day=None, hot_per_row=None):
    """Bytes for a measured database from its row counts. v0 uses the earlier per-row figures (before the refit)."""
    b = s['bytes']
    if v0:
        z = s['v0']
        e, t = v(z['entriesPerRow']), v(z['treatmentsPerRow'])
        hot = v(z['hotLoopDay']) / v(s['mix']['devicestatusPerDay'])['loop']
        sealed = sealed_per_day if sealed_per_day is not None else v(z['sealedLoopDay'])
    else:
        e, t, hot = v(b['entriesPerRow']), v(b['treatmentsPerRow']), v(b['hotPerRow'])
        sealed = sealed_per_day if sealed_per_day is not None else v(b['sealedPerKBCycle']) * v(s['mix']['dsKBPerCycle'])['loop']
    if hot_per_row is not None:
        hot = hot_per_row
    r = {k: float(x) for k, x in rows.items()}
    out = {'entries': r['entries'] * e, 'treatments': r['treatments'] * t,
           'sealed': r['sealedDays'] * sealed, 'hot': r['hotRows'] * hot}
    out['total'] = sum(out.values())
    return out


def validation(s, paid_loaded=None):
    val, kb = s['validation'], v(s['mix']['dsKBPerCycle'])
    fx = val['fixture3k']['rows']
    deep_kb = float(fx['deepKBPerCycle'])
    rows3k = {k: fx[k] for k in ('entries', 'treatments', 'sealedDays', 'hotRows')}
    out = []

    def row(name, label, pred, meas, note):
        meas = {k: float(x) for k, x in meas.items()} if meas else None
        miss = {k: (pred[k] / meas[k] - 1) if meas and meas.get(k) else None for k in pred} if meas else None
        out.append({'point': name, 'label': label, 'predicted': pred, 'measured': meas, 'miss': miss, 'note': note})

    v0_sealed_3k = v(s['v0']['sealedLoopDay']) * deep_kb / kb['loop']
    v0 = predict_fixture(s, rows3k, v0=True, sealed_per_day=v0_sealed_3k)
    row('K5 rerun 3k restore (v0)', 'measured', v0, val['k5r']['measuredBytes'],
        'v0 per-row figures (lean freeze, R6-SEALCMP Loop-shaped, kind-scaled)')
    row('R6-PGSIZE at LOADED (v0)', 'measured', v0, val['pgsize']['measuredBytes'], 'v0; R6-PGSIZE is the refit source')
    refit = predict_fixture(s, rows3k, sealed_per_day=v(s['bytes']['sealedPerKBCycle']) * deep_kb)
    row('K5 rerun 3k restore (refit)', 'measured', refit, val['k5r']['measuredBytes'],
        'refit on R6-PGSIZE; same fixture shape, so a repeatability check, not an independent test')
    ld = val['lDeep']
    for tag, kw in (('v0', dict(v0=True)), ('refit', dict(sealed_per_day=v(s['bytes']['sealedPerKBCycle']) * kb['loop']))):
        row('L-DEEP 100 tenants (%s)' % tag, 'measured', predict_fixture(s, ld['rows'], hot_per_row=1350.0, **kw),
            ld['measuredBytes'], 'Loop-shaped; hot rows at the lab''s own 1.35 KB per row (its partitions are not the round-6 mix)')
    if paid_loaded:
        row('paid run restore stage, size at LOADED (refit)', 'measured', refit, {'total': paid_loaded}, 'slotted in')
    else:
        out.append({'point': 'paid run restore stage, size at LOADED', 'label': 'pending', 'predicted': refit,
                    'measured': None, 'miss': None, 'note': 'slot in with --paid-loaded BYTES (pg_database_size at LOADED)'})
    return out


# ---------------------------------------------------------------- report
def table(s, tenants=(1000, 3000), months=(1, 6, 12), shapes=('none', 'low', 'high')):
    rows = []
    for n in tenants:
        for sh in shapes:
            p12, _ = project(s, n, 12, sh)
            p0, _ = project(s, n, 0, sh)
            vol, alert = volume(s, p12, p0)
            grow = n * per_tenant(s)['growthPerTenantDay'] * v(s['layout']['daysPerMonth'])
            for m in months:
                p, parts = project(s, n, m, sh)
                rows.append({'tenants': n, 'shape': sh, 'months': m, 'bytes': p, 'parts': parts,
                             'volumeGiB': vol / GiB, 'alertGB': alert / 1e9, 'usedOfVolume': p / vol,
                             'alertAtMonth': months_to(s, n, sh, alert), 'growthGBPerMonth': grow / 1e9,
                             'leadMonths': (vol - alert) / grow})
    return rows


def fmt_gb(x):
    return '%.1f' % (x / 1e9)


def markdown(s, rows, val):
    pt = per_tenant(s)
    g = pt['growthSplit']
    L = ['| tenants | migrated history | month | bytes at rest (GB) | of which history (GB) | volume rule (GiB) | used of volume | 70 % alert at month | growth GB/month | months from alert to full |',
         '|---|---|---|---|---|---|---|---|---|---|']
    names = {'none': 'none', 'low': '30 % × 3 y', 'high': '50 % × 6 y'}
    for r in rows:
        L.append('| %s | %s | %d | %s | %s | %d | %.0f %% | %.1f | %.1f | %.1f |' % (
            format(r['tenants'], ','), names[r['shape']], r['months'], fmt_gb(r['bytes']), fmt_gb(r['parts']['migrated']),
            r['volumeGiB'], 100 * r['usedOfVolume'], r['alertAtMonth'], r['growthGBPerMonth'], r['leadMonths']))
    L += ['', 'Per tenant-day growth %.1f kB (entries %.1f, treatments %.1f, sealed device status %.1f, dead-space +%d %%); '
          'hot device-status rows %.2f MB per tenant (max), %.2f MB (mean).' % (
              pt['growthPerTenantDay'] / 1e3, g['entries'] / 1e3, g['treatments'] / 1e3, g['sealed'] / 1e3, 100 * pt['dead'],
              pt['hotPerTenant'] / 1e6, pt['hotPerTenantMean'] / 1e6), '',
          '| validation point | label | predicted total (GB) | measured total (GB) | miss total | entries | treatments | sealed | hot | note |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for x in val:
        mm = x['miss'] or {}
        pc = lambda k: ('%+.0f %%' % (100 * mm[k])) if mm.get(k) is not None else '—'
        L.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            x['point'], x['label'], fmt_gb(x['predicted']['total']), fmt_gb(x['measured']['total']) if x['measured'] else 'pending',
            pc('total'), pc('entries'), pc('treatments'), pc('sealed'), pc('hot'), x['note']))
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tenants', default='1000,3000')
    ap.add_argument('--months', default='1,6,12')
    ap.add_argument('--paid-loaded', type=float, default=None, help='paid restore stage pg_database_size at LOADED, bytes')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    s = load()
    rows = table(s, tuple(int(x) for x in a.tenants.split(',')), tuple(int(x) for x in a.months.split(',')))
    val = validation(s, a.paid_loaded)
    if a.json:
        print(json.dumps({'perTenant': per_tenant(s), 'table': rows, 'validation': val}, indent=1))
    else:
        print(markdown(s, rows, val))


if __name__ == '__main__':
    main()
