import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes, randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { eventually, makeTemp } from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));
const key=()=>randomBytes(16).toString('hex');

test('the optional Draft profiles preserve only a valid previous profile, and never resurrect stale edited or source media', {timeout:20000},async t=>{
  const dir=await makeTemp(), id=randomUUID();
  const data=join(dir,'data'), capture=join(data,id), screen=join(capture,'screen.mov');
  const renderer=join(dir,'renderer.mjs');
  const gate=join(dir,'gate');
  await mkdir(capture,{recursive:true});
  await writeFile(screen,'controlled source identity');
  await writeFile(join(capture,'project.json'),JSON.stringify({screen:'screen.mov',duration:2,segments:[{start:0,end:2,rate:1}]}));
  // Test renderer: wait on an explicit fault latch, or atomically make a
  // marker receipt. Real codecs and pixel behavior are tested separately.
  await writeFile(renderer,`#!/usr/bin/env node
import {readFile,writeFile} from 'node:fs/promises';
const gate=process.env.TEST_PROFILE_GATE;
const arg=name=>process.argv[process.argv.indexOf(name)+1];
if ((await readFile(gate,'utf8').catch(()=>''))===arg('--fps')) {
  await writeFile(gate+'.entered','yes');
  const until=Date.now()+6000;
  while(Date.now()<until && (await readFile(gate,'utf8').catch(()=>''))===arg('--fps'))
    await new Promise(resolve=>setTimeout(resolve,12));
  process.exit(5);
}
await writeFile(arg('--output'),'draft-'+arg('--fps'));
`,{mode:0o700});
  const socket=createServer();socket.listen(0,'127.0.0.1');await once(socket,'listening');
  const {port}=socket.address();await new Promise(resolve=>socket.close(resolve));
  const token=key()+key(), origin='http://127.0.0.1:'+port;
  const child=spawn(process.execPath,['bridge.mjs'],{cwd,env:{...process.env,STILLFRAME_TOKEN:token,
    STILLFRAME_PORT:String(port),STILLFRAME_DATA:data,STILLFRAME_PYTHON:renderer,TEST_PROFILE_GATE:gate},stdio:'ignore'});
  const closed=once(child,'close');
  t.after(async()=>{if(child.exitCode===null&&child.signalCode===null)child.kill('SIGTERM');await closed;await rm(dir,{recursive:true,force:true});});
  async function request(route,body) {
    const r=await fetch(origin+'/api/'+route,{headers:{'X-Stillframe':token,'Content-Type':'application/json'},
      ...(body?{method:'POST',body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(4000)});
    return {code:r.status,value:await r.json()};
  }
  const status=async()=>(await request('status')).value;
  const observe=predicate=>eventually(async()=>{const p=(await status()).preview;return predicate(p)&&p;},5000);
  const mask=(p)=>fetch(p.url,{signal:AbortSignal.timeout(4000)});
  async function releaseGate() {
    await eventually(async()=>readFile(gate+'.entered').catch(()=>false),3500);
    await rm(gate+'.entered');
    await rm(gate);
  }
  await eventually(async()=>{try{return (await request('status')).code===200;}catch{return false;}});
  assert.equal((await request('open',{id})).value.previewProfiles,true);
  const body=(profile,requestId=key())=>({profile,requestId,projectId:id});
  assert.equal((await request('preview',{...body('motion60'),fps:59})).code,400);
  assert.equal((await request('preview',{...body('motion60'),projectId:randomUUID()})).code,409);
  assert.equal((await request('preview',{})).code,200);
  const fps30=await observe(p=>p.state==='done');
  assert.equal(fps30.profile,undefined);
  assert.equal(await (await mask(fps30)).text(),'draft-30');
  await writeFile(gate,'60');
  const doomed=body('motion60');
  assert.equal((await request('preview',doomed)).code,200);
  const pending=await observe(p=>p.state==='running');
  assert.equal(pending.attempt,doomed.requestId);
  assert.equal(await (await mask(fps30)).text(),'draft-30');
  assert.equal((await request('preview',body('draft30'))).code,409);
  await releaseGate();
  const restored=await observe(p=>p.state==='done');
  assert.equal(restored.rev,fps30.rev);
  assert.deepEqual(restored.switchFailure,{profile:'motion60',attempt:doomed.requestId});
  const explicit=body('motion60');
  assert.equal((await request('preview',explicit)).code,200);
  const fps60=await observe(p=>p.state==='done'&&p.attempt===explicit.requestId);
  assert.equal(await (await mask(fps60)).text(),'draft-60');
  assert.equal((await mask(fps30)).status,404);
  await writeFile(gate,'30');
  const back=body('draft30');
  assert.equal((await request('preview',back)).code,200);
  await observe(p=>p.state==='running');
  // Replace the source with the same bytes and a different inode. Never
  // republish the old draft as a fallback or accept its URL after that.
  const temp=join(capture,'new-source.mov');
  await writeFile(temp,await readFile(screen));await rename(temp,screen);
  assert.equal((await mask(fps60)).status,404);
  await releaseGate();
  const lost=await observe(p=>p.state==='error');
  assert.equal(lost.attempt,back.requestId);
  assert.equal(lost.switchFailure,undefined);
  assert.equal((await mask(fps60)).status,404);
  assert.equal((await request('preview',{})).code,200);
  const valid=await observe(p=>p.state==='done');
  await writeFile(gate,'60');
  assert.equal((await request('preview',body('motion60'))).code,200);
  const {project}=await status();
  assert.equal((await request('project',{projectId:id,project:{...project,segments:[{start:0,end:1,rate:1}]}})).code,200);
  assert.equal((await mask(valid)).status,404);
  await releaseGate();
  await observe(p=>p.state==='idle');
  assert.equal((await mask(valid)).status,404);
});
