'use strict';
// Execute the actual generated probe with loopback HTTP and synthetic SQL/socket
// process boundaries. This qualifies adapter wiring, not app/cluster behavior.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),http=require('node:http'),assert=require('node:assert/strict'),{EventEmitter}=require('node:events'),{createHash}=require('node:crypto'),{createRequire}=require('node:module');
(async()=>{
 const target=path.resolve(process.argv[2]),d=path.dirname(target),realRequire=createRequire(target),o=realRequire('./completed-oracle.cjs');
 const unavailable=process.argv[3]==='sql-unavailable';
 const interruptPrime=process.argv[3]==='interrupt-prime';
 // uncovered-slice: viewer owners name K 4 for two tenants (slices 0 and 3); the probe refuses before any socket opens.
 const uncovered=process.argv[3]==='uncovered-slice';
 const capacity=['capacity-off','capacity-on','capacity-late'].includes(process.argv[3]);
 // late: a probe write accepted after the controller's drain end moves the probe's own end out (drain-ends-on-condition).
 const late=process.argv[3]==='capacity-late';
 // refuse-handshake: the first handshake of tenant A is refused (connect_error) and the stock client retries it.
 const refuseHandshake=process.argv[3]==='refuse-handshake';
 // bounded: one handshake in flight, so B opens only after A's first frame.
 const bounded=process.argv[3]==='bounded';
 const order=[];
 const writer=capacity||process.argv[3]==='writer-driven';
 const witnessSql=process.argv[3]==='capacity-off'?'off':'on';
 const frameLedger=path.join(d,'frames-'+process.argv[3]+'.jsonl');
 const drainDeadline=path.join(d,'control-drain-'+process.argv[3]);
 let drainEndMs;
 const identity=['12345',1,'synthetic'];
 const ids=['11111111-1111-4111-8111-111111111111','22222222-2222-4222-8222-222222222222'];
 const tenants=ids.map((id,i)=>({id,host:(i?'b':'a')+'.example.test',token:'synthetic-'+i}));
 // A writer-driven evaluator selects core's native lifecycle contract, so its -completed row
 // carries the five-part digest (core native-selection.js; alignment 0424f7b3df).
 const digestFields=['evaluator-work-v2','synthetic_checkpoint','evaluator-sample',...(writer?['canonical-maintenance-active-plus2-v1','positive-int8-complete-pair-max-4611686018427387902-v1']:[])];
 const binding={kind:'evaluator-work-v2',pair:{core:'1'.repeat(40),deploy:'2'.repeat(40)},imageId:'sha256:'+'3'.repeat(64),instrument:'4'.repeat(64)};
 const intake=writer?{inputTransport:'writer-driven',trustedWorker:{activity:'synthetic_control'}}:{pgstream:{}};
 const config=o.source({...intake,consumer:'evaluator-sample',postgres:{namespaces:{clock:'synthetic_clock',checkpoint:'synthetic_checkpoint',entries:'synthetic_entries',devicestatus:'synthetic_devicestatus',treatments:'synthetic_treatments'}}},{completedOutput:{namespace:'synthetic_checkpoint',consumer:'evaluator-sample'}},binding);
 const stored=new Map(ids.map(t=>[t,[]])),sockets=[];let ordinal=0,queries=0,httpReads=0;
 const server=http.createServer((req,res)=>{
   const tenant=tenants.find(t=>t.host===req.headers.host);assert(tenant);
   if(req.url.startsWith('/api/v2/authorization/request/')){res.end(JSON.stringify({token:'synthetic-jwt'}));return;}
   // The HTTP follower's read: this tenant's stored rows, newest first (v1 entries).
   if(req.method==='GET'&&req.url.startsWith('/api/v1/entries.json?')){httpReads++;res.end(JSON.stringify(stored.get(tenant.id).slice().reverse()));return;}
   let body='';req.on('data',v=>body+=v);req.on('end',()=>{
     const doc={...JSON.parse(body)[0],_id:'synthetic-stored-'+(++ordinal)};if(writer)doc.srvModified=stored.get(tenant.id).length+1;stored.get(tenant.id).push(doc);res.end('{}');
     for(const socket of sockets.filter(s=>s.tenant===tenant.id))socket.deliver('dataUpdate',{sgvs:[{_id:doc._id,mills:doc.date,mgdl:doc.sgv}]});
     if(capacity&&ordinal===2){
       setTimeout(()=>sockets[0].deliver('dataUpdate',{sgvs:[{_id:'ordinary',device:'synthetic-pipeline',date:1234}]}),40);
     }
   });
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 function row(tenant){
   const docs=stored.get(tenant),last=docs.at(-1);if(!last)return null;
   const clock=String(docs.length),sgv={_id:last._id,mills:last.date,mgdl:last.sgv},observed=[clock,null,null,null,null,null];
   const result={tenant,stamp:clock,reader:binding,stored:docs,typed:{version:2,contractDigest:createHash('sha256').update(JSON.stringify(digestFields)).digest('hex'),observed,completed:observed,identity:'5'.repeat(64),digest:'6'.repeat(64),revision:clock,generation:null,enabled:true,arrayBounds:true,bodyMetadataAbsent:true},
     state:{kind:'evaluator-work-v2',observed:{clock},completed:{clock},output:{tenant,identity:'5'.repeat(64),inputCheckpoint:clock,outputRevision:docs.length,contentDigest:'6'.repeat(64),restoreGeneration:null,result:{emitted:[],requested:[],properties:{bgnow:{mean:last.sgv,last:last.sgv,mills:last.date,sgvs:[sgv]}}}}}};
   if(writer){
     result.writer={identity,generation:'1',phase:'active',evaluated:clock};
     result.typed.generation='1';
     result.state.output.restoreGeneration='1';
     Object.assign(result.state.output.result,{generation:'1',progress:'level-window',checkpoint:clock});
   }
   return result;
 }
 const io=(url,options)=>{
   assert.deepEqual(Array.from(options.transports),['websocket','polling']);
   const tenant=tenants.find(t=>t.host===new URL(url).hostname),s=new EventEmitter();s.id='synthetic-transport-'+tenant.id;s.tenant=tenant.id;s.deliver=s.emit.bind(s);s.close=()=>{};s.io={engine:{transport:{name:'websocket'}}};
   s.emit=(event,...args)=>{
     if(event!=='authorize')return s.deliver(event,...args);
     queueMicrotask(()=>{
       if(interruptPrime && tenant.id===ids[1]){
         s.connected=false;
         s.deliver('disconnect','io server disconnect');
         process.kill(process.pid,'SIGTERM');
       }else{order.push('frame:'+tenant.id);s.deliver('dataUpdate',{sgvs:[]});}
     });
     return true;
   };
   order.push('open:'+tenant.id);
   const refused=refuseHandshake&&tenant.id===ids[0]&&!sockets.some(x=>x.tenant===tenant.id);
   sockets.push(s);
   queueMicrotask(()=>{
     if(refused){s.deliver('connect_error',Error('xhr poll error'));setTimeout(()=>{s.connected=true;s.deliver('connect');},20);}
     else{s.connected=true;s.deliver('connect');}
   });
   return s;
 };
 fs.writeFileSync(path.join(d,'tenants.json'),JSON.stringify(tenants));
 const argv=['node',target,'--base','http://127.0.0.1:'+server.address().port,'--tenants',path.join(d,'tenants.json'),'--runid','synthetic-pipeline','--per','1','--clients','2','--viewerSetup',JSON.stringify({inFlight:bounded?1:64,transport:'websocket-first',scenario:'ordinary',stallSeconds:3}),'--probeEvery','1','--probeTenants','2','--maxWrites','2','--restart','0','--out',path.join(d,'probe.json'),'--signal',path.join(d,'.window')];
 if(interruptPrime||uncovered){
   const owners=path.join(d,'viewer-owners.json');
   fs.writeFileSync(owners,JSON.stringify({rule:'sha256-range-v1',members:uncovered?4:2,byTenant:{[ids[0]]:0,[ids[1]]:uncovered?3:1}}));
   argv.push('--viewerOwners',owners);
 }
 const child={execFile(exe,args,opts,callback){assert.equal(exe,'synthetic-python');assert.equal(args[1],'clinical-sql');assert.equal(opts.timeout,60000);queries++;return {stdin:{end(query){assert(query.startsWith('SELECT '));if(writer&&query.includes('json_object_agg')){setImmediate(()=>callback(null,JSON.stringify({identity,tenants:Object.fromEntries(ids.map(id=>[id,['1','0']]))})));return;}if(unavailable){setImmediate(()=>callback(Object.assign(Error('observer unavailable'),{code:1}),'',''));return;}setImmediate(()=>callback(null,ids.filter(id=>query.includes("'"+id+"'")).map(row).filter(Boolean).map(r=>JSON.stringify(r)).join('\n')));}}};}};
 if(capacity){
   argv.push('--witnessSql',witnessSql,'--frameLedger',frameLedger,'--viewerDrainUntil',drainDeadline,'--httpFollowerEvery','100');
   fs.rmSync(path.join(d,'http-reads.jsonl'),{force:true});   // the modes share one directory
   if(late)argv.push('--drainAfterAcceptMs','900');
   drainEndMs=Date.now()+450;
   fs.writeFileSync(drainDeadline,String(drainEndMs));
 }
 let watchdog;
 try{
   await new Promise((resolve,reject)=>{
     watchdog=setTimeout(()=>reject(Error('SYNTHETIC_PROBE_TIMEOUT')),10000);
     const fakeProcess={argv,hrtime:process.hrtime,env:{M7_RUN_PURPOSE:'discovery',M7_COMPLETION_SOURCE:JSON.stringify(config),K8S_PYTHON:'synthetic-python',K8S_ADAPTER:'synthetic-adapter',K8S_RUN_DIRECTORY:d},
       pid:process.pid,kill:process.kill.bind(process),once:process.once.bind(process),off:process.off.bind(process),
       exit(code){code?reject(Error('GENERATED_PROBE_EXIT_'+code)):resolve();}};
     const require_=name=>name==='socket.io-client'?{io}:name==='node:child_process'?child:realRequire(name);
     const context={require:require_,process:fakeProcess,console:{log(){},error:reject},__dirname:d,Buffer,URL,performance,setTimeout:(f,ms)=>setTimeout(f,capacity&&ms<1000?ms:Math.min(ms,10)),clearTimeout,setImmediate};
     vm.runInNewContext(fs.readFileSync(target,'utf8'),context,{filename:target});
   });
   const probe=JSON.parse(fs.readFileSync(path.join(d,'probe.json'))),ledger=JSON.parse(fs.readFileSync(path.join(d,'probe-accounting.json')));
   assert.deepEqual(probe.viewerSetup.initial,{connected:2,firstFrames:2,transports:{websocket:2},
     handshakeErrors:refuseHandshake?1:0,retriedSockets:refuseHandshake?1:0});
   assert.equal(probe.viewerSetup.inFlightPeak,bounded?1:2);
   if(bounded)assert.deepEqual(order.slice(0,4),['open:'+ids[0],'frame:'+ids[0],'open:'+ids[1],'frame:'+ids[1]]);
   if(late){
     assert(probe.drain.lastAcceptedMs+900>drainEndMs,'the synthetic write is accepted late enough to matter');
     assert.equal(probe.viewerDrainEndMs,probe.drain.lastAcceptedMs+900);
     assert.equal(probe.drain.endMs,probe.viewerDrainEndMs);
   }else if(capacity){
     assert.equal(probe.viewerDrainEndMs,drainEndMs);
     const frames=fs.readFileSync(frameLedger,'utf8').trim().split('\n').map(row=>JSON.parse(row));
     assert(frames.some(frame=>frame.keys.entries.includes(1234)));
     assert(frames.every(frame=>frame.atMs<=drainEndMs));
     assert.equal(ledger.attempts,2);assert.equal(probe.window.writes.ok,2);assert.equal(probe.window.deliveredFrames,2);
     // The HTTP follower saw each accepted mark through the public API, on the probe's clock.
     const reads=fs.readFileSync(path.join(d,'http-reads.jsonl'),'utf8').trim().split('\n').map(row=>JSON.parse(row));
     assert(httpReads>=2&&reads.length===2&&reads.every(r=>r.event==='http-read'&&r.atMs<=drainEndMs&&r.documents.probe.length===1));
     assert.equal(probe.args.httpFollowerEveryMs,100);
     if(witnessSql==='off'){
       assert.equal(queries,0);
       assert.equal(probe.durableOutputObservation.collector.queries,0);
       assert.equal(probe.durableOutputObservation.status,'NOT_COLLECTED');
       assert.equal(probe.completedOutput,undefined);
       assert.equal(probe.window.evaluationMissedWithin120s,null);
       assert.equal(probe.window.writeToEvaluationMs,null);
       return;
     }
   }
   if(process.argv[4]){
     fs.writeFileSync(process.argv[4],JSON.stringify({config,stored:Object.fromEntries([...stored].map(([id,docs])=>[id,{probe:docs.length}]))}));
   }
   if(unavailable){
     assert.equal(probe.completedOutput.observerFailure.code,'M7_PROBE_SQL_OBSERVATION_UNAVAILABLE');
     assert.equal(ledger.admissionsClosed,true);assert(ledger.attempts>0);
     assert.equal(probe.window.writes.ok,ledger.attempts);assert.equal(probe.window.deliveredFrames,ledger.attempts);
     console.log(JSON.stringify({durable:probe.completedOutput.clinicalTiming.durableObserved,attempts:ledger.attempts,frames:probe.window.deliveredFrames,queries}));
     return;
   }
   assert.equal(probe.completedOutput.witnesses.length,2);assert.equal(ledger.attempts,2);assert.equal(probe.window.deliveredFrames,2);assert(queries>0);
   {
     const timing=probe.completedOutput.clinicalTiming;
     assert.equal(timing.contract,'clinical-timing-from-acceptance-v2');
     assert(probe.completedOutput.witnesses.every(w => Number.isFinite(w.acceptedAt) && w.requestToAcceptanceMs>=0));
     assert.equal(timing.accepted,2);assert.equal(timing.durableObserved,2);assert.equal(timing.matchedFrames,2);
     assert.equal(timing.acceptanceToCompletionMs.n,2);assert.equal(timing.acceptanceToFrameMs.n,2);
     assert.equal(timing.delivered,2);
     assert.equal(probe.durableOutputObservation.drain.perWriteObservationBudgetMs,undefined);
     assert.equal(probe.durableOutputObservation.drain.clinicalDeadlineMs,120000);
   }

   console.log('PASS actual generated probe -> raw SQL/stored/clinical/client-frame/accounting wiring; synthetic SQL/socket boundaries, loopback HTTP only');
 }finally{clearTimeout(watchdog);server.closeAllConnections();await new Promise(resolve=>server.close(resolve));}
})().catch(e=>{console.error(e);process.exitCode=1;});
