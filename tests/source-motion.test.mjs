import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {randomBytes,randomUUID} from 'node:crypto';
import {once} from 'node:events';
import {mkdir,writeFile,readFile,rm,copyFile,rename,symlink,readdir} from 'node:fs/promises';
import {join} from 'node:path';
import {createServer} from 'node:net';
import {fileURLToPath} from 'node:url';
import {test} from 'node:test';
import {eventually,makeTemp} from './support.mjs';
const root=fileURLToPath(new URL('..',import.meta.url));
const ffmpeg=process.env.STILLFRAME_FFMPEG || 'ffmpeg';
const actual=process.env.STILLFRAME_PYTHON || 'python3';
const reqId=()=>randomBytes(16).toString('hex');

async function setup(t,delay=false) {
  const tmp=await makeTemp(), dir=join(tmp,'projects');
  await mkdir(dir);
  const testProject = {duration:4,screen:'screen.mov',mic:'mic.m4a',segments:[{start:0,end:4,rate:1}]};
  const a=randomUUID(), b=randomUUID(), file=join(dir,a,'screen.mov');
  await mkdir(join(dir,a));await mkdir(join(dir,b));
  for (const [id,title] of [[a,'Motion A'],[b,'Motion B']]) {
    await writeFile(join(dir,id,'project.json'),JSON.stringify({...testProject,title}));
    await writeFile(join(dir,id,'mic.m4a'),'optional media deliberately invalid; do not read');
  }
  const args=['-v','error','-f','lavfi','-i','testsrc2=s=256x144:r=60:d=4','-f','lavfi','-i','sine=f=543:r=48000:d=4',
    '-vf',"select='not(between(n,120,122))'",'-filter_threads','1','-fps_mode','passthrough','-enc_time_base','1/6000',
    '-video_track_timescale','6000','-bsf:v','setts=duration=100','-c:v','libx264','-preset','ultrafast','-threads','1','-bf','0','-c:a','aac',file];
  const r=spawnSync(ffmpeg,args,{timeout:15000}); assert.equal(r.status,0,r.stderr?.toString());
  await copyFile(file,join(dir,b,'screen.mov'));
  const gate=join(tmp,'gate'),started=join(tmp,'started'),python=join(tmp,'python-stillframe');
  if (delay) {
    await writeFile(python,'#!'+process.execPath+'\n'+`
const fs=require('node:fs'), {spawn}=require('node:child_process');
if (!process.argv.includes('--source-window')) {process.exit(4);}
fs.appendFileSync(${JSON.stringify(started)},'1');
const timer=setInterval(()=>{if (fs.existsSync(${JSON.stringify(gate)})) {
clearInterval(timer);const p=spawn(${JSON.stringify(actual)},process.argv.slice(2),{stdio:'inherit'});p.on('close',c=>process.exit(c));
}},20);
`,{mode:0o700});
  }
  const server=createServer();server.listen(0,'127.0.0.1');await once(server,'listening');
  const {port}=server.address();await new Promise(resolve=>server.close(resolve));
  const token=randomBytes(32).toString('hex'), origin='http://127.0.0.1:'+port;
  const bridge=spawn(process.execPath,['bridge.mjs'],{cwd:root,env:{...process.env,STILLFRAME_PORT:String(port),STILLFRAME_TOKEN:token,STILLFRAME_DATA:dir,STILLFRAME_PYTHON:delay?python:actual},stdio:['ignore','ignore','pipe']});
  let errors='';bridge.stderr.on('data',v=>errors+=v);
  t.after(async()=>{if(bridge.exitCode===null&&bridge.signalCode===null) {const done=once(bridge,'close');bridge.kill();await done;}await rm(tmp,{force:true,recursive:true});});
  async function api(route,data,auth=true) {
    const r=await fetch(origin+'/api/'+route,data===undefined?{headers:auth?{'X-Stillframe':token}:{}}:{
      method:'POST', headers:{...(auth?{'X-Stillframe':token}:{}),'Content-Type':'application/json'},body:JSON.stringify(data)});
    return {status:r.status,body:await r.json()};
  }
  await eventually(async()=>{if(bridge.exitCode!==null)throw Error(errors);try{return(await api('status')).status===200;}catch{return false;}});
  const open=async id=>{const r=await api('open',{id});assert.equal(r.status,200,JSON.stringify(r.body));return r.body;};
  const s=await open(a);
  const input=()=>({projectId:a,epoch:s.motionEpoch,requestId:reqId(),fps:60,startUs:0,endUs:3e6});
  return {api,input,file,dir,open,a,b,s,gate,started,origin};
}
test('Source motion scans only the authenticated original and never mutates media or Project state', {timeout:20000},async t=>{
  const {api,input,file,dir,a,s,open}=await setup(t);
  const start=await readFile(file), manifest=await readFile(join(dir,a,'project.json'));
  assert.equal((await api('source-motion',input(),false)).status,403);
  assert.equal((await api('source-motion',{...input(),path:'screen.mov'})).status,400);
  assert.equal((await api('source-motion',{...input(),fps:59.94})).status,400);
  assert.equal((await api('source-motion',{...input(),endUs:31e6})).status,400);
  assert.equal((await api('source-motion',{...input(),endUs:4e6+1})).status,400);
  const req=input();
  const x=await api('source-motion',req);
  assert.equal(x.status,200,JSON.stringify(x.body));
  assert.deepEqual(x.body,{requestId:req.requestId,samples:177,intervals:176,longIntervals:1,
    meanMs:16.950758,worstMs:66.666667,worstAt:1.983333});
  const quiet=await api('source-motion',{...input(),startUs:1,endUs:100});
  assert.equal(quiet.status,200,JSON.stringify(quiet.body));
  assert.deepEqual([quiet.body.samples,quiet.body.meanMs,quiet.body.worstAt],[0,null,null]);
  const status=(await api('status')).body;
  assert.equal(status.preview.state,'idle');assert.equal(status.export.state,'idle');
  assert.deepEqual(status.project,s.project);
  const read=await fetch(status.sourceUrl,{headers:{Range:'bytes=0-15'}});
  assert.equal(read.status,206);assert.equal((await read.arrayBuffer()).byteLength,16);
  assert.deepEqual(await readFile(file),start);
  assert.deepEqual(await readFile(join(dir,a,'project.json')),manifest);
  assert.deepEqual((await readdir(join(dir,a))).sort(),['mic.m4a','project.json','screen.mov']);
  const reopened=await open(a);
  assert.notEqual(reopened.motionEpoch,s.motionEpoch);
  assert.equal((await api('source-motion',input())).status,409);
  await rename(file,join(dir,a,'other.mov'));
  await symlink('other.mov',file);
  const symlinked=await api('source-motion',{...input(),epoch:reopened.motionEpoch});
  assert.equal(symlinked.status,404);assert.doesNotMatch(symlinked.body.error,/\/|\.mov/);
});
test('Canceled, concurrent and stale original-source jobs cannot surface stale results', {timeout:20000},async t=>{
  const {api,input,file,dir,a,b,open,gate,started}=await setup(t,true);
  const canceled=input();
  const pin=q=>({projectId:q.projectId,epoch:q.epoch,requestId:q.requestId});
  assert.deepEqual(await api('source-motion/cancel',pin(canceled)),{status:200,body:{ok:true}});
  assert.equal((await api('source-motion',canceled)).status,409);
  const track=async n=>eventually(async()=>{try{return(await readFile(started,'utf8')).length===n;}catch{return false;}});
  let req=input(), result=api('source-motion',req);
  await track(1);
  assert.equal((await api('source-motion',input())).status,409);
  assert.equal((await api('source-motion/cancel',pin(req))).status,200);
  assert.equal((await result).status,409);
  req=input();result=api('source-motion',req);await track(2);
  const opened=await open(b);
  assert.equal((await result).status,409);
  assert.equal((await api('status')).body.projectId,b);
  const newest=await open(a);
  req={...input(),epoch:newest.motionEpoch};result=api('source-motion',req);await track(3);
  await copyFile(join(dir,b,'screen.mov'),join(dir,a,'replacement.mov'));
  await rename(join(dir,a,'replacement.mov'),file);
  await writeFile(gate,'release');
  const changed=await result;
  assert.equal(changed.status,409);assert.match(changed.body.error,/recording changed/i);
  assert.doesNotMatch(changed.body.error,/\//);
});

test('The deadline stops a stalled check and permits an explicit new check', {timeout:22000},async t=>{
  const {api,input,gate}=await setup(t,true);
  const started=performance.now();
  const expired=await api('source-motion',input());
  const elapsed=performance.now()-started;
  assert.equal(expired.status,409);
  assert.match(expired.body.error,/timed out/i);
  assert.ok(elapsed>=7600 && elapsed<12500,elapsed);
  await writeFile(gate,'release');
  const retry=await api('source-motion',input());
  assert.equal(retry.status,200,JSON.stringify(retry.body));
  assert.equal(retry.body.longIntervals,1);
  const s=(await api('status')).body;
  assert.equal(s.preview.state,'idle');
  assert.equal(s.export.state,'idle');
});
