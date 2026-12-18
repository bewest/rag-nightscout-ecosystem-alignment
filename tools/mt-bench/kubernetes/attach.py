"""Attach the exact released native runner in the fixture's inherited, finite cgroup."""
import datetime as dt,hashlib,json,os,re,socket,subprocess,sys,time
from pathlib import Path
from lifecycle_config import fixture_config
import kube_retry
control=fixture_config(Path(sys.argv[1]))
d=Path(control['caseDirectory'])
runtime=d/'runtime'
point = sys.argv[3] if len(sys.argv) == 4 and sys.argv[2] == '--point' else None
if point is not None and (not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,30}', point) or point not in control['loadPoints']):
    raise ValueError('K8S_POINT_UNKNOWN')
source = d/'points'/point if point else d
live = runtime/'points'/point if point else runtime
if point:
    live.mkdir(mode=0o700, parents=True, exist_ok=False)
K=Path(__file__).resolve().parent
read=lambda f:json.loads(f.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2)+'\n');p.chmod(0o600)
def ref(p):return {'path':str(p),'sha256':sha(p)}
e=read(d/'environment.json');m=read(source/'intent.json');ns=e['namespace'];uid=read(runtime/'custody.json')['namespaceUid'];now=time.time()
dl=read(runtime/'deadlines.json');until=dt.datetime.fromisoformat(dl['workUntil']).timestamp()-5
os.umask(0o077)
base=source/'native-run-template.json' if point else Path(control['runTemplate']['path'])
cfg=read(base)
for key in ('pins','completion','workload','ordinaryRosterTenants'):cfg.pop(key,None)
core=Path(control['coreRepository'])
cfg['driver']['coreRepository']=str(core)
k6=Path(control['k6'])
cfg['driver'].update(k6=str(k6),k6Sha256=sha(k6));cfg['readonlyGuard']=str(Path(control['readonlyGuard']))
cfg.update(context=e['context'],runId=e['runId'],namespace=ns,tenants=e['tenantCount'],deadlines={k:v.replace('+00:00','Z') for k,v in dl.items()})
import stage_bounds
STAGE_BOUNDS=control.get('stageBounds') or {}
if STAGE_BOUNDS.get('viewer-priming'):
    # execute.py waits for the viewers' first frames; its bound and the stop's directory travel in the environment.
    os.environ.update(NS_STAGE_BOUND_VIEWER_PRIMING=str(STAGE_BOUNDS['viewer-priming']),NS_STAGE_STOP_DIR=str(runtime))
def execute(label,args,deadline=1800):
    path=live/(label+'.log')
    stage,stop=stage_bounds.effective(label,STAGE_BOUNDS)
    if stop is not None:deadline=min(deadline,stop)
    remaining=min(deadline,until-time.time())
    if remaining<=0:raise RuntimeError('ATTACH_WORK_DEADLINE')
    write(live/(label+'-command-bound.json'), {'requestedSeconds':deadline, 'effectiveSeconds':remaining,
          'originalWorkUntil':dl['workUntil'], 'safetyMarginSeconds':5})
    began=time.monotonic()
    with path.open('xb') as f:
        try:
            result=subprocess.run([str(x) for x in args],stdout=f,stderr=subprocess.STDOUT,timeout=remaining)
        except subprocess.TimeoutExpired:
            # A diagnostic stop, not a verdict: report where the stage was and keep the namespace for diagnosis.
            stage_bounds.stop_if_bound(stage,stop,remaining,runtime,began,path.read_text(errors='replace')[-300:],str(path),kubectl=kub)
            raise
    if result.returncode:
        if label == 'load' and point and phase_actors.scored_point(packet):
            return path
        detail=sorted(set(re.findall(r'\b(?:K8S_|M7_|PRIMER_)[A-Z_]{2,88}',path.read_text(errors='replace')[-2500:])))
        write(live/'attachment-refusal.json',{'stage':label,'exit':result.returncode,'codes':detail})
        raise RuntimeError('ATTACH_'+label)
    return path
HISTORY_READ_SECONDS=int(os.environ.get('K8S_HISTORY_READ_SECONDS','900'))
exp=[sys.executable,'-B',K/'experiment.py'];ad=[sys.executable,'-B',K/'adapter.py']
obj=read(runtime/'latest-edge.json');edge=obj['name'];edgeuid=obj['uid']
kub=[cfg['kubectl'],'--context',cfg['context'],'-n',ns]
def edge_id():return kube_retry.check_output(kub+['get','pod',edge,'-o','jsonpath={.metadata.uid}'],timeout=12).decode()
assert edge_id()==edgeuid
forward_log=live/'forward.log';packet=live/'packet'; apiport=control.get('edgePort',8080)
forward=None
import edge_access
service=kube_retry.check_output(kub+['get','service','edge','-o','jsonpath={.spec.clusterIP} {.spec.ports[0].port}'],timeout=12).decode().split()
direct=edge_access.base_url(cfg['context'],ns,int(service[1]),service[0])
try:
    if direct:
        # In-cluster controller: the edge Service, no port-forward (edge_access.py).
        write(live/'edge-access.json',{'mode':'service','baseUrl':direct,'podUid':edgeuid})
        cfg['baseUrl']=direct
    else:
        log=forward_log.open('xb');forward=subprocess.Popen(kub+['port-forward','--address','127.0.0.1','pod/'+edge,':'+str(apiport)],stdout=log,stderr=subprocess.STDOUT)
        begin=time.monotonic()
        while time.monotonic()-begin<22 and forward.poll() is None:
            match=re.search(r'Forwarding from 127\.0\.0\.1:(\d+) -> '+str(apiport),forward_log.read_text())
            if match:break
            time.sleep(.2)
        else:raise RuntimeError('EDGE_FORWARD_UNAVAILABLE')
        cfg['baseUrl']='http://127.0.0.1:'+match[1]
    assert edge_id()==edgeuid
    import fixture
    import kube_adapter as k
    private = runtime/'fixture'
    location = 'pod' if m['primerLocation'] == 'controller' else m['primerLocation']
    inventory = read(d/'inventory.json')
    primer = next(obj for obj in k.manifests(read(source/'render.json')) if k.key(obj) == 'Job/primer')
    held = read(runtime/'fixture-reader.json') if (runtime/'fixture-reader.json').exists() else None
    prior = None
    if point:
        import phase_actors
        import native_join
        k.need(m['profile']['workload'].get('pointId') == point, 'POINT_MARKER_CHANGED')
        api = fixture.runner(kub, until)
        claim = inventory['storage']['claims']['postgres']
        storage = phase_actors.storage_identity(api, ns, uid, e['runId'], claim)
        position = control['loadPoints'].index(point)
        if position:
            previous = control['loadPoints'][position-1]
            prior = read(runtime/'points'/previous/'phase-identity.json')
            k.need(prior['pointId'] == previous, 'POINT_PREDECESSOR_CHANGED')
            job, = (obj for obj in k.manifests(read(source/'render.json')) if k.key(obj) == native_join.JOB)
            job_uid = phase_actors.new_job(api, ns, e['runId'], storage, prior, job, until)
        else:
            job_uid = phase_actors.owned_uid(api, 'job', 'k6', e['runId'])
    inside = None
    plan_file = runtime/'connectors'/'connector-plan.private.json'
    # vcpool connectors: entered once, in the reader, where the roster's root secrets live (connectors/stage.py). A fresh COPY case
    # enters them after the restore (a second reader, below): followers start against a populated database and the restore never
    # meets rows a connector wrote. (The connector-entry Job path leaves a Job pod the run's observations refuse, POD_ROSTER_CHANGED.)
    if cfg.get('connectors') and sys.argv[2:] != ['--seed-history']:
        sys.path.insert(0, str(K/'connectors'))
        import stage as connector_stage
        def inside(kubectl, pod, rows):
            connector_stage.enter_in_reader(kubectl, pod, rows, cfg, runtime/'connectors', until)
    roster = private/'data-roster.private.json'
    if prior:
        k.need(sha(roster) == prior['rosterSha256'], 'POINT_FIXTURE_ROSTER_CHANGED')
        tenants = read(roster)
        reuse = read(runtime/'fixture.json')['reuse']
    else:
        tenants, reuse = fixture.read_roster(kub, primer, inventory, private, cfg['tenants'], until, location, held, None if 'freshCopy' in control else inside)
    if inside is not None and plan_file.is_file():
        cfg['connectors']['planFile'] = str(plan_file)
    if prior and cfg.get('connectors'):
        k.need(plan_file.is_file(), 'POINT_CONNECTOR_PLAN_MISSING')
        activation = read(runtime/'points'/previous/'packet'/'load'/'connectors.json')
        cfg['connectors']['previousEntryMs'] = activation['enteredAt']
    from populated_history import BASELINE, run as prepare_history
    if len(sys.argv) == 3 and sys.argv[2] == '--seed-history':
        pg = read(live/'latest-postgres.json')
        client = k.Client(cfg)
        client.request_seconds = HISTORY_READ_SECONDS
        def sql(query):
            def uid():
                return client.call(['get','pod',pg['name'],'-o','jsonpath={.metadata.uid}'], timeout=20).decode()
            if uid() != pg['uid']:
                raise RuntimeError('K8S_HISTORY_POSTGRES_CHANGED')
            # The history readback scans every stored document (about 2 min at 10k tenants); it gets
            # its own limit inside the work deadline, not the adapter's 20 s observation default.
            result = k.postgres_read(client, pg['name'], cfg['roles']['postgres']['container'], query,
                                     timeout=max(1, min(HISTORY_READ_SECONDS, until - time.time())))
            if uid() != pg['uid']:
                raise RuntimeError('K8S_HISTORY_POSTGRES_CHANGED')
            return result
        write(live/'populated-history.json', prepare_history(m['profile']['history'], tenants, cfg['baseUrl'],
                                                            sql, until, 0))
        raise SystemExit(0)
    rerun = control.get('fixture', {}).get('rerun')
    if control.get('fixture', {}).get('mode') == 'restore' and m['profile']['history'] != BASELINE and not rerun:
        cfg['restoredHistory'] = True
        # Reuse runs no history census: the fixture record's import-time readback digest stands for it.
        record = read(Path(control['fixture']['directory'])/'fixture.json')
        assert record.get('history') == m['profile']['history'], 'RESTORED_HISTORY_SPEC_CHANGED'
        cfg['restoredFixture'] = {'catalog': control['fixture'].get('digest'), 'fixtureId': record.get('fixtureId'),
                                  'historyLogicalSha256': record.get('historyLogicalSha256'),
                                  'archiveSha256': (record.get('archive') or {}).get('sha256'),
                                  'dataChecksums': __import__('fixture_copy').data_checksums_label(record)}
        if 'continuation' in record:
            cfg['restoredFixture']['continuation'] = record['continuation']
    cfg['tenantsFile'] = str(roster)
    if not prior:
        write(roster, tenants)
        write(runtime/'fixture.json', {'location':location,'reuse':reuse,'tenants':len(tenants)})
    instance={'config':str(live/'input.json'),'inventory':str(d/'inventory.json'),'render':str(source/'render.json'),
              'binding':control['bindingDirectory']}
    write(live/'instance.json',instance)
    selected = control['candidate']
    pair = {'core':selected['coreCommit'], 'deploy':selected['deployCommit']}
    cfg['completion'] = fixture.completion(kub,cfg['roles'],pair,selected['appImageId'],k.instrument()['sha256'])
    if 'freshCopy' in control and prior:
        # A later point runs on the first point's restore: same database and roster, the first point's receipt, no second COPY.
        import fresh_copy
        first = read(runtime/'points'/control['loadPoints'][0]/'input.json')['freshCopy']
        if first['rosterSha256'] != sha(roster) or list(fresh_copy.identity(kub, e['runId'])) != first['identity']:
            raise ValueError('K8S_FRESH_COPY_DATABASE_OR_ROSTER_CHANGED')
        cfg['freshCopy'] = first
    elif rerun:
        # rerun_snapshot.py: the four claims are clones of the first run's snapshot; no COPY Job runs. Its LOADED receipt
        # stands for this run's (this run's namespace, PostgreSQL Pod and harness; the catch-up from this run's evaluator
        # start), and fresh_copy.loaded reports the history's age (anchorAgeMs), as for a fresh restore.
        import fresh_copy, fixture_copy, rerun_snapshot
        native = json.loads(kube_retry.check_output(kub + ['get', 'job', 'k6', '-o', 'json'], timeout=15))
        if (native['metadata']['labels'].get('nightscout.org/run-id') != e['runId']
                or native['spec'].get('suspend') is not True or native.get('status', {}).get('startTime')):
            raise ValueError('K8S_FRESH_COPY_DRIVER_EARLY')
        uids = fresh_copy.identity(kub, e['runId'])
        if uids[0] != uid:
            raise ValueError('K8S_FRESH_COPY_NAMESPACE_CHANGED')
        manifest = fixture_copy.read_manifest(control['fixture']['directory'])
        k.need(manifest['fixtureId'] == rerun['fixtureId'], 'RERUN_SNAPSHOT_REFERENCE')
        evaluators = json.loads(kube_retry.check_output(kub + ['get', 'pods', '-l', rerun_snapshot.EVALUATOR + ',nightscout.org/run-id='
                                                               + e['runId'], '-o', 'json'], timeout=15))['items']
        starts = []
        for pod in evaluators:
            states = [c.get('state', {}).get('running', {}).get('startedAt') for c in pod.get('status', {}).get('containerStatuses', [])]
            k.need(states and all(states), 'RERUN_SNAPSHOT_EVALUATOR_START')
            starts.extend(dt.datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp() for t in states)
        k.need(starts, 'RERUN_SNAPSHOT_EVALUATOR_START')
        stages = read(runtime/'stages.json')
        claims = next(row['monoMs'] for row in stages if row['stage'] == 'fixture claims')
        timings = {'claimsToStoresReadySeconds': rerun_snapshot.stage_seconds(stages, 'fixture claims', 'private-admin'),
                   'claimsToLoadedSeconds': round((time.monotonic_ns() / 1e6 - claims) / 1000, 1),
                   'timingBasis': 'lifecycle step "fixture claims" to stores Ready (step "private-admin") and to this receipt'}
        pins = dict(pair, harness=k.instrument()['commit'])
        options = control['freshCopy']
        result = rerun_snapshot.receipt(manifest, uids, pins, int(max(starts) * 1000), timings)
        fresh_copy.loaded(result, options, m['profile'], pins, uids, until)
        write(live/'fresh-copy-receipt.json', result)
        alarms = m['profile']['workload'].get('catchupAlarms')
        if alarms is not None:
            import catchup_alarms
            enabled = manifest['rerun'].get('catchupAlarms')
            k.need(enabled and enabled.get('spec') == catchup_alarms.validate(alarms), 'RERUN_SNAPSHOT_CATCHUP_ALARMS_CHANGED')
            cfg['catchupAlarms'] = enabled
            write(live/'catchup-alarms-enable.json', enabled)
        cfg['freshCopy'] = {'options': options, 'source': pins, 'rosterSha256': sha(roster),
                            'receipt': result, 'identity': list(uids)}
        if inside is not None:
            fixture.read_roster(kub, primer, inventory, runtime/'connector-reader', cfg['tenants'], until, location, None, inside)
            k.need(plan_file.is_file(), 'CONNECTOR_PLAN_MISSING')
            cfg['connectors']['planFile'] = str(plan_file)
    elif 'freshCopy' in control:
        import fresh_copy
        if read(runtime/'fixture.json')['reuse'] == 'reused':
            raise ValueError('K8S_FRESH_COPY_FIXTURE_SCOPE')
        native = kube_retry.check_output(kub + ['get', 'job', 'k6', '-o', 'json'], timeout=15)
        job = json.loads(native)
        if (job['metadata']['labels'].get('nightscout.org/run-id') != e['runId']
                or job['spec'].get('suspend') is not True or job.get('status', {}).get('startTime')):
            raise ValueError('K8S_FRESH_COPY_DRIVER_EARLY')
        uids = fresh_copy.identity(kub, e['runId'])
        if uids[0] != uid:
            raise ValueError('K8S_FRESH_COPY_NAMESPACE_CHANGED')
        options = control['freshCopy']
        pins = dict(pair, harness=k.instrument()['commit'])
        roster_sha = sha(roster)
        alarms = m['profile']['workload'].get('catchupAlarms')
        if alarms is not None:
            # The alarm subset (catchup_alarms.py, C5(1) gate): timeago alerts through admin's environment PUT, before the
            # restore, while the tenants hold no clinical data, so the catch-up after the restore's pending mark is unprimed.
            import catchup_alarms, tenant_sets
            sys.path.insert(0, str(K/'connectors'))
            import stage as connector_stage
            sets = m['profile']['population'].get('sets')
            tail = tenant_sets.ordinals(tenant_sets.validate(sets, len(tenants))['import']) if sets else []
            inv = read(d/'inventory.json')
            placement = dict(inv.get('placement') or {}, imagePullSecrets=inv.get('imagePullSecrets') or [])
            cfg['catchupAlarms'] = catchup_alarms.enable(connector_stage.kubectl_call(kub), catchup_alarms.subset(tenants, alarms['share'], tail),
                                                         alarms, ns, e['images'].get('tooling', e['images']['app']), {cfg['ownerLabel']: e['runId']}, placement,
                                                         seconds=max(60, min(900, int(until - time.time()))))
            write(live/'catchup-alarms-enable.json', cfg['catchupAlarms'])
        result = fresh_copy.run(execute, options, m['profile'], d/'inventory.json', roster, pins,
                                cfg['completion'], cfg['context'], live)
        if fresh_copy.identity(kub, e['runId']) != uids or sha(roster) != roster_sha:
            raise ValueError('K8S_FRESH_COPY_DATABASE_OR_ROSTER_CHANGED')
        fresh_copy.loaded(result, options, m['profile'], pins, uids, until)
        cfg['freshCopy'] = {'options': options, 'source': pins, 'rosterSha256': roster_sha,
                            'receipt': result, 'identity': list(uids)}
        if 'rerunCapture' in control:
            # rerun_snapshot.py: cut the four claims at LOADED, before the connectors are entered (a rerun enters its own).
            # The capture is an aid to a rerun: a failed cut is recorded and the run goes on.
            import rerun_snapshot
            def kcall(args, body=None):
                return subprocess.run(kub + list(args), input=json.dumps(body).encode() if body else None, check=True,
                                      capture_output=True, timeout=60).stdout
            try:
                cut = rerun_snapshot.cut(kcall, ns, read(d/'stages/fixture-snapshots.json'), time.time)
            except Exception as error:
                cut = {'status': 'FAILED', 'code': type(error).__name__}
            write(runtime/rerun_snapshot.CUT, dict(cut, receipt=result, catchupAlarms=cfg.get('catchupAlarms')))
        if inside is not None:
            # After the restore (first point only): a new reader pod holds the roster while the connectors are entered (the first reader is gone).
            fixture.read_roster(kub, primer, inventory, runtime/'connector-reader', cfg['tenants'], until, location, None, inside)
            k.need(plan_file.is_file(), 'CONNECTOR_PLAN_MISSING')
            cfg['connectors']['planFile'] = str(plan_file)
    write(live/'input.json',cfg)
    execute('prepare',exp+['prepare',source/'intent.json',live/'instance.json',packet])
    execute('observe',ad+['observe',packet])
    # Capture read-only SQL independently of optional client measurements.
    try:execute('sql',ad+['observe-sql',packet,live/'sql'],120)
    except RuntimeError:pass
    # The catch-up gate first (execute.gate_before_access): the access witness runs on caught-up roles.
    gate=m['profile']['workload'].get('catchupGate')
    if gate is not None:
        execute('catchup',ad+['catchup',packet],{**{'deadlineSeconds':3600},**(gate if isinstance(gate,dict) else {})}['deadlineSeconds']+120)
        if 'freshCopy' in control:
            fresh_copy.require_catchup(read(packet/'catchup-gate.json'), len(tenants))
    # The access witness before load. A witness that could not be observed (a timeout, a lost read) is an
    # UNMEASURED field and is asked again after the drain; it does not stop a point that has been paid for.
    # A wrong answer (verdict FAIL) stops it here.
    def access(label):
        try:
            execute(label,ad+['access',packet],65)
        except (RuntimeError,subprocess.TimeoutExpired):
            failure=read(packet/'access-failure.json') if (packet/'access-failure.json').is_file() else {'verdict':'UNMEASURED','code':'K8S_ACCESS_BOUND'}
            if failure.get('verdict')=='FAIL':raise
            (live/'attachment-refusal.json').unlink(missing_ok=True)
            return {'verdict':'UNMEASURED','code':failure.get('code')}
        return {'verdict':read(packet/'access.json').get('verdict')}
    witness=access('access')
    pre=read(source/'preflight.json');profile=m['profile']
    actor=cfg['driver']['hostId']
    assert actor==cfg['observer']['hostId']
    mode=cfg.get('resourceAccounting','limits-v1')
    assert mode in ('limits-v1','requests-v1') and pre['trialEnvelope'].get('resourceAccounting','limits-v1')==mode,'RESOURCE_ACCOUNTING_MISMATCH'
    grant={'version':1,'status':'RELEASED','existingCapacityOnly':True,'context':cfg['context'],**cfg['deadlines'],
           'resourceAccounting':mode,
           'preflight':ref(source/'preflight.json'),'experimentSha256':sha(source/'intent.json'),'placementMode':'scheduler',
           'fixtures':[{'runId':e['runId'],'namespace':ns,'namespaceUid':uid,'runSha256':sha(packet/'run.json')}]}
    write(live/'grant.json',grant)
    execute('load',exp+['run',packet,live/'grant.json',sha(live/'grant.json')],until-time.time())
    if witness['verdict']!='PASS':
        for name in ('access.json','access-failure.json'):
            if (packet/name).is_file():(packet/name).rename(packet/name.replace('.json','.before-load.json'))
        try:
            after = access('access-after-drain')
            write(live/'access-rerun.json',{'beforeLoad':witness,'afterDrain':after})
        finally:
            import write_outcomes
            target = packet/'experiment/result.json'
            result = read(target)
            if 'writeOutcomes' in result:
                write_outcomes.attach_access(result,packet)
                write(target,result)
    if point:
        record = read(packet/'load/native-load.json')
        marker = native_join.stage_runid(read(packet/'run.json'))
        k.need(record.get('capture') == 'CAPTURED' and record['process']['complete'] and
               (packet/'load/runid').read_text().strip() == record['runId'] == marker and
               record['namespaceUid'] == uid and record['jobUid'] == job_uid and
               record['inputSecretUid'] == phase_actors.owned_uid(api, 'secret', 'ns-k6-inputs', e['runId']),
               'POINT_NATIVE_CAPTURE_CHANGED')
        k.need(storage == phase_actors.storage_identity(api, ns, uid, e['runId'], claim), 'POINT_RESTORE_CHANGED')
        write(live/'phase-identity.json', {**storage, 'pointId':point, 'marker':marker, 'jobUid':job_uid,
            'inputSecretUid':record['inputSecretUid'], 'rosterSha256':sha(roster),
            'verdict':read(packet/'experiment/result.json')['verdict']})
except Exception as error:
    # For a point and for the load run alike (controller_attach.run reads it into K8S_CONTROLLER_ATTACH_FAILED).
    # Subprocess errors can include private command arguments. Retain only the refusal code.
    code = str(error)
    write(live/'phase-failure.json', {'pointId': point, 'code': code if re.fullmatch(
        r'(?:K8S_|M7_|ATTACH_)[A-Za-z0-9_:-]+', code) else type(error).__name__})
    raise
finally:
    if forward and forward.poll() is None:
        forward.terminate()
        try:forward.wait(timeout=8)
        except subprocess.TimeoutExpired:forward.kill();forward.wait()
    if forward:write(live/'forward-closed.json',{'pid':forward.pid,'returncode':forward.returncode,'podUid':edgeuid})
