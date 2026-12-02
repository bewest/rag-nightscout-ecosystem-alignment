"""K receipt signals, round 5 lane HS (register F28, F29, F30): per-slice rows, the first-binding-resource line and the
deep/shallow read pages. Signals only: nothing here fails a run (C5(1), no-invented-gates). Each function returns
`{'verdict': 'OBSERVED', ...}` or `{'verdict': 'UNMEASURED', 'reason'}`, never a green default.

  slice_rows        per point and role (evaluator, realtime, api): K (pods), served and watched per slice, completions or
                    frames or requests per second, event-loop utilisation (ELU), CPU cores and the stage p95 with its n,
                    over the steady window. Promoted from the K4 step-1 extractor (artifacts round4-campaign-K4,
                    step1/extract.py); the queries are the same.
  binding_resource  one line per point naming the first resource to bind, by the USE method: the measured utilisation of
                    each candidate, the one highest, and whether it crossed a decided bound. Only ELU >= 0.9 is a decided
                    bound; the other candidates report their ratio and are never marked bound. Candidates: ELU per node role,
                    CPU throttling (share of throttled CFS periods), PostgreSQL CPU against its cores, active backends, one
                    pg_stat_activity wait-event sample per sampler interval (statements.jsonl `waits`/`states`). Pool waits
                    have no instrument (NO-INSTRUMENT, listed, not required). When any required candidate is UNMEASURED
                    the line is UNMEASURED and names no resource: a resource cannot be called the first to bind while a
                    candidate was not looked at. With all measured, a crossed decided bound is named first, else the highest
                    reported ratio (a ratio is not strictly comparable across resources; it is the order to look in, not a verdict; counts such as active
                    backends are reported and not ranked).
                    Node CPU (all containers against the node's allotted cores) is a further reported candidate; at or above
                    NODE_CPU_SATURATED the line carries a placement limitation (roles without CPU limits show no throttling).
  pages_by_tag      read pages of deep against shallow tenants: UNMEASURED with its reason. pg_stat_statements carries no
                    tenant, and no product counter splits pages by tenant; the stage figures by tag are in stage_split.
"""
import json
from pathlib import Path

ELU_BOUND = 0.9   # the decided figure (brief R5-HS, register F28)
ROLES = ('evaluator', 'realtime', 'api')
HOST_MEM_AVAILABLE_LOW = 0.10   # reported levels, not gates: MemAvailable at or below this share of MemTotal, or major page faults at or above
HOST_MAJFAULT_RATE = 1000.0     # this rate per second, is flagged as a placement limitation (K5 rerun: 2.3 GB of 64 GB available, ~6,600/s)
NODE_CPU_SATURATED = 0.8   # a reported level, not a gate: node CPU use at or above this share of its allotted cores is flagged as a placement limitation


def unmeasured(reason):
    return {'verdict': 'UNMEASURED', 'reason': reason}


def read(path):
    try:
        return json.loads(Path(path).read_bytes())
    except (OSError, ValueError):
        return None


def by(server, expr, at, key='pod'):
    return {r['labels'].get(key): r['value'] for r in server.query(expr, at)}


def slice_rows(server, window, owners=None):
    """{role: {K, bySlice: {pod: row}}} over [window.start, window.end]. `owners` is viewer-owners.json (tenant -> realtime
    slice ordinal), which gives the served tenants per realtime slice."""
    w = max(1, int(window['end'] - window['start']))
    at, W = window['end'], '[%ds]' % w
    out = {}
    for role in ROLES:
        sel = '{role="%s"}' % role
        elu = by(server, 'sum by(pod)(increase(nodejs_eventloop_utilization_histogram_sum%s%s))/'
                         'sum by(pod)(increase(nodejs_eventloop_utilization_histogram_count%s%s))' % (sel, W, sel, W), at)
        cpu = by(server, 'sum by(pod)(rate(process_cpu_seconds_total%s%s))' % (sel, W), at)
        rows = {pod: {'elu': elu.get(pod), 'cpuCores': cpu.get(pod)} for pod in sorted(set(elu) | set(cpu)) if pod}
        if role == 'evaluator':
            slices = {r['labels'].get('pod'): r['labels'].get('slice')
                      for r in server.query('max by(pod,slice)(nightscout_evaluator_resident_tenants)', at)}
            served = by(server, 'avg by(pod)(avg_over_time(nightscout_evaluator_resident_tenants%s))' % W, at)
            rate = by(server, 'sum by(pod)(rate(nightscout_evaluator_phase_seconds_count{phase="completion"}%s))' % W, at)
            p95 = by(server, 'histogram_quantile(0.95, sum by(pod,le)(increase(nightscout_evaluator_completion_lag_seconds_bucket%s)))' % W, at)
            n = by(server, 'sum by(pod)(increase(nightscout_evaluator_completion_lag_seconds_count%s))' % W, at)
            for pod, row in rows.items():
                row.update(slice=slices.get(pod), served=served.get(pod), watched=None, completionsPerSecond=rate.get(pod),
                           stageP95Seconds=p95.get(pod), stageN=n.get(pod), stage='accepted -> evaluator output (completion lag)')
        elif role == 'realtime':
            watched = by(server, 'avg by(pod)(avg_over_time(nightscout_realtime_connected_sockets%s))' % W, at)
            rate = by(server, 'sum by(pod)(rate(nightscout_realtime_frame_lag_seconds_count%s))' % W, at)
            p95 = by(server, 'histogram_quantile(0.95, sum by(pod,le)(increase(nightscout_realtime_frame_lag_seconds_bucket%s)))' % W, at)
            n = by(server, 'sum by(pod)(increase(nightscout_realtime_frame_lag_seconds_count%s))' % W, at)
            owned = {}
            for ordinal in ((owners or {}).get('byTenant') or {}).values():
                owned[ordinal] = owned.get(ordinal, 0) + 1
            for pod, row in rows.items():
                ordinal = int(pod.rsplit('-', 1)[-1]) if pod.rsplit('-', 1)[-1].isdigit() else None
                row.update(slice=ordinal, served=owned.get(ordinal) if owned else None, watched=watched.get(pod),
                           framesPerSecond=rate.get(pod), stageP95Seconds=p95.get(pod), stageN=n.get(pod),
                           stage='realtime frame lag')
        else:
            rate = by(server, 'sum by(pod)(rate(nightscout_http_request_seconds_count%s%s))' % (sel, W), at)
            p95 = by(server, 'histogram_quantile(0.95, sum by(pod,le)(increase(nightscout_http_request_seconds_bucket%s%s)))' % (sel, W), at)
            n = by(server, 'sum by(pod)(increase(nightscout_http_request_seconds_count%s%s))' % (sel, W), at)
            for pod, row in rows.items():
                row.update(slice=None, served=None, watched=None, requestsPerSecond=rate.get(pod), stageP95Seconds=p95.get(pod),
                           stageN=n.get(pod), stage='HTTP request duration')
        out[role] = {'K': len(rows), 'bySlice': rows}
    if not any(v['K'] for v in out.values()):
        return unmeasured('no role series (nodejs_eventloop_utilization, process_cpu_seconds) in the load snapshot')
    return {'verdict': 'OBSERVED', 'windowSeconds': w, 'source': 'load metrics snapshot (metrics-tsdb.tar)', 'roles': out}


def activity(path, window):
    """pg_stat_activity samples of statements.jsonl inside the window: {'samples', 'active': mean, 'waitShare', 'waits'}."""
    path = Path(path)
    if not path.is_file():
        return unmeasured('no statements.jsonl')
    rows = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row.get('waits'), dict) and isinstance(row.get('states'), dict) and window['start'] <= row.get('at', 0) <= window['end']:
            rows.append(row)
    if not rows:
        return unmeasured('no wait-event sample inside the window (statements.jsonl has none: the sampler predates the wait-event read, or it failed)')
    waits, active, waiting = {}, 0, 0
    for row in rows:
        for name, count in row['waits'].items():
            waits[name] = waits.get(name, 0) + count
            active += count
            waiting += count if name != 'Running' else 0
    top = sorted(waits.items(), key=lambda kv: -kv[1])[:5]
    return {'verdict': 'OBSERVED', 'samples': len(rows), 'meanActiveBackends': round(active / len(rows), 2),
            'maxActiveBackends': max(sum(r['waits'].values()) for r in rows),
            'waitingShare': round(waiting / active, 4) if active else 0.0,
            'topWaits': [{'event': k, 'samples': v, 'share': round(v / active, 4)} for k, v in top] if active else []}


def host_memory(path, window):
    """Host MemAvailable (min) and major page-fault rate (max) over the window, from host_memory.py's log. A reported signal:
    `placementLimitation` is set at HOST_MEM_AVAILABLE_LOW or HOST_MAJFAULT_RATE, nothing fails. UNMEASURED without samples."""
    rows = []
    try:
        for line in Path(path).read_text().splitlines():
            try:
                at, avail, total, faults = (float(x) for x in line.split())
            except ValueError:
                continue
            rows.append((at, avail, total, faults))
    except OSError:
        return unmeasured('no host-memory.log (host_memory.py was not run beside the case)')
    # one sample before the window anchors the first fault rate
    inside = [r for r in rows if window['start'] <= r[0] <= window['end']]
    if not inside:
        return unmeasured('no host memory sample inside the window')
    before = [r for r in rows if r[0] < window['start']]
    series = ([before[-1]] if before else []) + inside
    rates = [(b[3] - a[3]) / (b[0] - a[0]) for a, b in zip(series, series[1:]) if b[0] > a[0] and b[3] >= a[3]]
    low = min(inside, key=lambda r: r[1])
    share = low[1] / low[2]
    top = max(rates) if rates else None
    flag = share <= HOST_MEM_AVAILABLE_LOW or (top is not None and top >= HOST_MAJFAULT_RATE)
    return {'verdict': 'OBSERVED', 'samples': len(inside), 'availableMinMiB': round(low[1] / 1024), 'totalMiB': round(low[2] / 1024),
            'availableMinShare': round(share, 4), 'majorFaultsPerSecMax': round(top, 1) if top is not None else None,
            'placementLimitation': flag}


def cluster(server, namespace, window):
    """Per-container CPU throttling share and PostgreSQL CPU against its cores, from the cluster Prometheus (cAdvisor)."""
    w = max(1, int(window['end'] - window['start']))
    sel = '{namespace="%s",container!="",container!="POD"}' % namespace
    at = window['end']
    thr = by(server, 'sum by(container)(increase(container_cpu_cfs_throttled_periods_total%s[%ds]))/'
                     'sum by(container)(increase(container_cpu_cfs_periods_total%s[%ds]))' % (sel, w, sel, w), at, 'container')
    used = by(server, 'sum by(container)(rate(container_cpu_usage_seconds_total%s[%ds]))' % (sel, w), at, 'container')
    limit = by(server, 'max by(container)(kube_pod_container_resource_limits{namespace="%s",resource="cpu"})' % namespace, at, 'container')
    request = by(server, 'max by(container)(kube_pod_container_resource_requests{namespace="%s",resource="cpu"})' % namespace, at, 'container')
    # Node CPU: every container of every namespace on the cluster (the kubelet exports no root-cgroup series), against the
    # cores the kubelet advertises as allocatable. Pods without CPU limits show no throttling, so saturation shows only here.
    node_used = by(server, 'sum(rate(container_cpu_usage_seconds_total{container!="",container!="POD"}[%ds]))' % w, at, 'container')
    node_alloc = by(server, 'max(kube_node_status_allocatable{resource="cpu"})', at, 'container')
    return {'throttledShare': thr, 'cpuCores': used, 'limit': limit, 'request': request,
            'nodeCpu': {'used': node_used.get(None), 'allocatable': node_alloc.get(None)}}


def binding_resource(slices, activity_signal, cluster_figures, node_cores=None, host=None):
    """The first-binding-resource line. slices: slice_rows(); activity_signal: activity(); cluster_figures: cluster() or None.
    node_cores: the cores the node is allotted when that is fewer than the kubelet advertises (a cpuset pin of a kind node),
    else the advertised allocatable is the base. Node CPU is a reported signal: at or above NODE_CPU_SATURATED the line adds
    a placement limitation, it never fails anything. host: host_memory(), a reported candidate (min available memory, max
    major-fault rate) that is listed and flagged but never ranked and never makes the line UNMEASURED."""
    missing, candidates = [], {}
    if not isinstance(slices, dict) or slices.get('verdict') != 'OBSERVED':
        missing.append('eventLoop: ' + str((slices or {}).get('reason') or 'no slice rows'))
    else:
        for role, cell in slices['roles'].items():
            values = [r['elu'] for r in cell['bySlice'].values() if r['elu'] is not None]
            if values:
                worst = max(values)
                candidates['elu:' + role] = {'ratio': round(worst, 4), 'measure': 'event-loop utilisation, worst slice of %d' % len(values),
                                             'bound': worst >= ELU_BOUND}
            elif cell['K']:
                missing.append('eventLoop:%s: no ELU series' % role)
    if cluster_figures is None:
        missing.append('cluster: no cluster metrics snapshot (CPU throttling, PostgreSQL CPU)')
    else:
        throttled = {c: v for c, v in cluster_figures['throttledShare'].items() if v is not None and c in ROLES + ('postgres',)}
        if throttled:
            worst = max(throttled, key=throttled.get)
            candidates['cpuThrottling'] = {'ratio': round(throttled[worst], 4), 'measure': 'share of throttled CFS periods, worst container: ' + worst,
                                           'bound': None}
        elif any(c in cluster_figures['cpuCores'] for c in ROLES + ('postgres',)):
            # cAdvisor exports CFS periods only for a container with a CPU limit; the container's CPU usage is there, its
            # throttling series is not: no limit, so nothing to throttle (the requests-only pods of the K cases).
            candidates['cpuThrottling'] = {'ratio': 0.0, 'bound': None,
                                           'measure': 'no CFS series for the role containers whose CPU usage is present: no CPU limit, so no throttling'}
        else:
            missing.append('cluster: no CFS throttling or CPU usage series')
        cores = cluster_figures['limit'].get('postgres') or cluster_figures['request'].get('postgres')
        used = cluster_figures['cpuCores'].get('postgres')
        if cores and used is not None:
            basis = 'limit' if cluster_figures['limit'].get('postgres') else 'request'
            candidates['postgresCpu'] = {'ratio': round(used / cores, 4), 'measure': 'PostgreSQL CPU %.2f cores against its %s of %s' % (used, basis, cores),
                                         'bound': None}
        else:
            missing.append('cluster: no PostgreSQL CPU or core figure')
    node, placement = (cluster_figures or {}).get('nodeCpu') or {}, False
    allotted = node_cores or node.get('allocatable')
    if node.get('used') is not None and allotted:
        ratio = node['used'] / allotted
        placement = ratio >= NODE_CPU_SATURATED
        candidates['nodeCpu'] = {'ratio': round(ratio, 4), 'bound': None, 'placementLimitation': placement,
                                 'measure': 'node CPU %.2f cores in use (all containers; kubelet and system excluded, so a lower bound) against %s allotted cores (%s)' % (
                                     node['used'], allotted, 'cpuset pin' if node_cores else 'kubelet allocatable')}
    elif cluster_figures is not None:
        candidates['nodeCpu'] = {'ratio': None, 'bound': None, 'measure': 'UNMEASURED: no node CPU or allocatable series in the cluster snapshot'}
    host_flag = False
    if isinstance(host, dict) and host.get('verdict') == 'OBSERVED':
        host_flag = host['placementLimitation']
        candidates['hostMemory'] = {'ratio': None, 'bound': None, 'placementLimitation': host_flag,
                                    'measure': 'host MemAvailable min %d MiB of %d (%.1f%%), major page faults max %s/s; reported, not ranked' % (
                                        host['availableMinMiB'], host['totalMiB'], 100 * host['availableMinShare'], host['majorFaultsPerSecMax'])}
    else:
        candidates['hostMemory'] = {'ratio': None, 'bound': None, 'measure': 'UNMEASURED: ' + str((host or {}).get('reason') or 'no host memory sampler')}
    if not isinstance(activity_signal, dict) or activity_signal.get('verdict') != 'OBSERVED':
        missing.append('waitEvents: ' + str((activity_signal or {}).get('reason') or 'no pg_stat_activity samples'))
    else:
        candidates['waitEvents'] = {'ratio': activity_signal['waitingShare'],
                                    'measure': 'share of active backends waiting on a wait event; top: ' +
                                               ', '.join('%s %.0f%%' % (t['event'], 100 * t['share']) for t in activity_signal['topWaits'][:3]),
                                    'bound': None}
        # Active backends are a count, not a share of a capacity: reported, never ranked.
        candidates['activeBackends'] = {'ratio': None, 'bound': None,
                                        'measure': 'mean active backends %s (max %s), not ranked' % (activity_signal['meanActiveBackends'], activity_signal['maxActiveBackends'])}
    out = {'basis': 'USE method; only ELU >= %s is a decided bound, every other ratio is a reported utilisation' % ELU_BOUND,
           'candidates': candidates, 'poolWaits': {'verdict': 'NO-INSTRUMENT', 'reason': 'no pool-wait metric in the product'}}
    if missing:
        return {'verdict': 'UNMEASURED', 'reason': '; '.join(missing), 'firstBinding': None, **out}
    ranked = {k: v for k, v in candidates.items() if v['ratio'] is not None}
    ranked = {k: v for k, v in ranked.items() if v['bound']} or ranked   # a decided bound crossed outranks a reported ratio
    first = max(ranked, key=lambda k: ranked[k]['ratio'])
    return {'verdict': 'OBSERVED', 'firstBinding': first, 'bound': bool(ranked[first]['bound']),
            'line': '%s %s (%s)%s%s' % (first, ranked[first]['ratio'], ranked[first]['measure'],
                                        '' if ranked[first]['bound'] else '; no decided bound crossed',
                                        '; node CPU at %s of its allotted cores: a placement limitation, the roles had little CPU headroom' % candidates['nodeCpu']['ratio']
                                        if placement else '') +
            ('; host memory low (available %s MiB min, major faults %s/s max): a placement limitation, the host paged' % (
                host['availableMinMiB'], host['majorFaultsPerSecMax']) if host_flag else ''),
            'placementLimitation': placement or host_flag, **out}


def pages_by_tag():
    return unmeasured('pg_stat_statements has no tenant dimension and the product has no per-tenant page counter; '
                      'a deep-against-shallow page split needs a product metric (not added here); stage figures by tag are in stageSplit.byTag')
