"""TOKEN-RENEW: the real workload.js (node vm, k6 imports mocked) renews a tenant's JWT before its exp and after a Bearer 401."""
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import adapter
from workload import generate

JS = r'''const fs=require('node:fs'),vm=require('node:vm');
const [file,rowsJson,plan]=process.argv.slice(1),wire=[],samples=[];let status=201,iteration=0;
const c={__VU:1,__ENV:{BASE_URL:'http://synthetic.invalid',TENANTS_FILE:'unused',RUN_ID:'synthetic-renew',RUN_START:String(Date.now()),DURATION:'1',ACCEL:'1',HOT_FACTOR:'1',SHAPES:'w_treatments_v3'},
 console:{log(){},error(){}},SharedArray:function(n,f){return f()},open:()=>rowsJson,exec:{scenario:{get iterationInTest(){return iteration}}},
 encoding:{b64decode:(s,enc,fmt)=>Buffer.from(s,'base64url').toString('utf8')},
 Counter:class{constructor(name){this.name=name}add(value){samples.push(this.name)}},
 http:{expectedStatuses:()=>null,
  get(url,params){wire.push({method:'GET',path:url.replace(/^http:\/\/[^/]*/,''),host:params.headers.Host});return {status:200,body:JSON.stringify({token:'renewed.'+params.headers.Host})}},
  post(url,body,params){wire.push({method:'POST',path:url.replace(/^http:\/\/[^/]*/,''),auth:params.headers.Authorization,host:params.headers.Host});return {status}},
  request(){throw Error('unexpected')}}};
vm.createContext(c);vm.runInContext(fs.readFileSync(file,'utf8').replace(/^import .*;$/gm,'').replace(/export (const|function) /g,'$1 '),c);
for(const step of JSON.parse(plan)){iteration=step.i;status=step.status;vm.runInContext('w_treatments_v3()',c);}
process.stdout.write(JSON.stringify({wire,renewals:samples.filter(n=>n==='m7_jwt_renewals').length,requests:samples.filter(n=>n==='m7_jwt_renewal_requests').length}));'''


def jwt(iat, exp):
    part = lambda value: base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip('=')
    return part({'alg': 'EdDSA'}) + '.' + part({'iat': iat, 'exp': exp}) + '.sig'


class Renewal(unittest.TestCase):
    def run_plan(self, rows, plan):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'workload.js'; generate(adapter.ROOT, file)
            out = subprocess.check_output(['node', '-e', JS, str(file), json.dumps(rows), json.dumps(plan)], text=True, timeout=20)
        return json.loads(out)

    def test_due_jwt_is_renewed_before_the_bearer_write_and_a_fresh_one_is_not(self):
        import time
        now = int(time.time())
        rows = [{'id': 'a', 'host': 'a.test', 'token': 'tok-a', 'jwt': jwt(now - 110, now + 10)},   # 120 s token, 10 s left: due
                {'id': 'b', 'host': 'b.test', 'token': 'tok-b', 'jwt': jwt(now, now + 28800)}]       # fresh 8 h token
        out = self.run_plan(rows, [{'i': 0, 'status': 201}, {'i': 1, 'status': 201}, {'i': 0, 'status': 201}])
        self.assertEqual([(w['method'], w['path']) for w in out['wire']],
                         [('GET', '/api/v2/authorization/request/tok-a'), ('POST', '/api/v3/treatments'),
                          ('POST', '/api/v3/treatments'), ('POST', '/api/v3/treatments')])
        self.assertEqual(out['wire'][1]['auth'], 'Bearer renewed.a.test')
        self.assertEqual(out['wire'][2]['auth'], 'Bearer ' + rows[1]['jwt'])
        self.assertEqual(out['wire'][3]['auth'], 'Bearer renewed.a.test')   # held, not renewed again
        self.assertEqual((out['requests'], out['renewals']), (1, 1))

    def test_bearer_401_renews_before_the_next_request_without_retrying(self):
        import time
        now = int(time.time())
        rows = [{'id': 'a', 'host': 'a.test', 'token': 'tok-a', 'jwt': jwt(now, now + 28800)}]
        out = self.run_plan(rows, [{'i': 0, 'status': 401}, {'i': 0, 'status': 201}])
        self.assertEqual([(w['method'], w['path']) for w in out['wire']],
                         [('POST', '/api/v3/treatments'), ('GET', '/api/v2/authorization/request/tok-a'), ('POST', '/api/v3/treatments')])
        self.assertEqual(out['wire'][2]['auth'], 'Bearer renewed.a.test')
        self.assertEqual((out['requests'], out['renewals']), (1, 1))


if __name__ == '__main__':
    unittest.main()
