import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { randomBytes } from 'node:crypto';
import { rm, writeFile, readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { makeTemp, eventually } from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));
const tracker=`
import argparse, json, pathlib, sys, time
p=argparse.ArgumentParser()
for name in ('source','mask','output'):
    p.add_argument('--'+name,type=pathlib.Path,required=True)
a=p.parse_args()
m=json.loads(a.mask.read_text())
assert a.source.name=='screen.mov' and a.source.is_file()
assert set(m)=={'start','end','x','y','width','height','anchor'}
time.sleep(.35)
if m['anchor']>1.9:
    sys.exit('No confident template for testing.')
s,e=m['start'],m['end']
a.output.write_text(json.dumps({'keyframes':[{'t':s,'x':m['x'],'y':m['y']},{'t':s+.75,'x':m['x']+.1,'y':m['y']}],
    'lost':[{'start':s+1,'end':e}]}))
`;

for (const backend of ['opencv','vision','swift']) test(backend+' dispatcher tracks and preserves prior masks on failure',{timeout:20000},async t=>{
  const temp=await makeTemp(),trackerPath=join(temp,'tracker.py');
  t.after(()=>rm(temp,{recursive:true,force:true}));
  await writeFile(trackerPath,backend!=='opencv'?'#!/usr/bin/env python3\n'+tracker:tracker,{mode:0o700});
  const socket=createServer().listen(0,'127.0.0.1');
  await once(socket,'listening');
  const {port}=socket.address();
  await new Promise((resolve,reject)=>socket.close(e=>e?reject(e):resolve()));
  const token=randomBytes(32).toString('hex'), statusURL='http://127.0.0.1:'+port+'/api/';
  const p=spawn(process.execPath,['bridge.mjs'],{
    cwd,stdio:['ignore','pipe','pipe'],
    env:{...process.env,STILLFRAME_TRACKER:backend==='opencv'?trackerPath:'',STILLFRAME_NATIVE_TRACKER:backend==='vision'?trackerPath:'',STILLFRAME_SWIFT_TRACKER:backend==='swift'?trackerPath:'',STILLFRAME_TOKEN:token,STILLFRAME_PORT:String(port),STILLFRAME_DATA:join(temp,'projects')},
  });
  const closed=once(p,'close');
  t.after(async()=>{p.kill();await closed;});
  const headers={'X-Stillframe':token,'Content-Type':'application/json'};
  async function api(path,value){
    const r=await fetch(statusURL+path,value===undefined?{headers}:{method:'POST',headers,body:JSON.stringify(value)});
    return {code:r.status,value:await r.json()};
  }
  await eventually(async()=>{try{return (await api('status')).value.phase==='idle';}catch{return false;}});
  const {value:demo}=await api('demo',{});
  const baseMask={start:1,end:4,x:.2,y:.25,width:.16,height:.15,kind:'solid'};
  const project={...demo.project,masks:[baseMask]};
  assert.equal((await api('project',{project,projectId:demo.projectId})).code,200);
  assert.equal((await api('track-mask',{index:0,anchor:4})).code,400);
  assert.equal((await api('track-mask',{index:0,anchor:1.5,projectId:'old'})).code,409);
  assert.equal((await api('track-mask',{index:0,anchor:1.5,projectId:demo.projectId})).value.tracking.state,'running');
  assert.equal((await api('preview',{})).code,409);
  const done=await eventually(async()=>{
    const {value:s}=await api('status');
    if(s.tracking.state==='error') throw Error(s.tracking.message);
    return s.tracking.state==='done' && s;
  });
  const path=done.project.masks[0].tracking;
  assert.equal(done.tracking.backend,backend);
  assert.equal(done.tracking.lostCount,1);
  assert.deepEqual(path.lost,[{start:2,end:4}]);
  assert.equal(path.keyframes[1].x,.2+.1);
  assert.deepEqual(JSON.parse(await readFile(join(temp,'projects',demo.projectId,'project.json'),'utf8')).masks[0].tracking,path);
  assert.equal((await api('track-mask',{index:0,anchor:2})).value.tracking.state,'running');
  const failed=await eventually(async()=>{
    const {value:s}=await api('status');return s.tracking.state==='error' && s;
  });
  assert.match(failed.tracking.message,/No confident template/);
  assert.deepEqual(failed.project.masks[0].tracking,path);
  await eventually(async()=>!(await readdir(join(temp,'projects',demo.projectId))).some(name=>name.startsWith('.tracking-')));
});
