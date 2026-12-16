import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {readFile,writeFile,readdir,mkdir,rm,copyFile} from 'node:fs/promises';
import {randomBytes,randomUUID} from 'node:crypto';
import {once} from 'node:events';
import {createServer} from 'node:net';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {makeTemp,eventually} from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));

test('a reopened project rejects delayed transcription; the matching local job keeps identity',{timeout:20000},async t=>{
  if(process.env.STILLFRAME_TEST_SKIP_RENDER==='1'||spawnSync('ffmpeg',['-version'],{stdio:'ignore'}).status!==0) { t.skip('FFmpeg unavailable');return; }
  const dir=await makeTemp(), data=join(dir,'projects'), cli=join(dir,'fixture'), model=join(dir,'model-marker');
  const makeProject=async()=>{
    const id=randomUUID(), path=join(data,id);await mkdir(path,{recursive:true});
    await copyFile(join(cwd,'Demo','screen.mov'),join(path,'screen.mov'));
    // A tiny local PCM tone; FFmpeg probes the RIFF header, independently of
    // the canonical mic.m4a asset filename. No device or model is involved.
    const n=8000, wav=Buffer.alloc(44+n*2);
    wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
    wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
    wav.writeUInt32LE(16000,24);wav.writeUInt32LE(32000,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
    wav.write('data',36);wav.writeUInt32LE(n*2,40);
    for(let i=0;i<n;i++) wav.writeInt16LE(Math.round(1000*Math.sin(i*2*Math.PI/16)),44+2*i);
    await writeFile(join(path,'mic.m4a'),wav);
    await writeFile(join(path,'project.json'),JSON.stringify({screen:'screen.mov',mic:'mic.m4a',duration:1,
      segments:[{start:0,end:1,rate:1}],captions:[],style:{}}));
    return {id,path};
  };
  const a=await makeProject(), b=await makeProject();
  await writeFile(model,'Local marker for test double, not a Whisper model.');
  await writeFile(cli,`#!${process.execPath}
const a=process.argv.slice(2);
require('node:fs').writeFileSync(a[a.indexOf('-of')+1]+'.srt',"1\\n00:00:00,100 --> 00:00:00,400\\nSynthetic receipt cue\\n");
`,{mode:0o700});
  const reserve=createServer();reserve.listen(0,'127.0.0.1');await once(reserve,'listening');
  const {port}=reserve.address();await new Promise(resolve=>reserve.close(resolve));
  const token=randomBytes(32).toString('hex');
  const node=spawn(process.execPath,['bridge.mjs'],{cwd,env:{...process.env,STILLFRAME_TOKEN:token,
    STILLFRAME_PORT:String(port),STILLFRAME_DATA:data,STILLFRAME_WHISPER_MODEL:model,STILLFRAME_WHISPER:cli},stdio:'ignore'});
  const closed=once(node,'close');
  t.after(async()=>{if(node.exitCode===null&&node.signalCode===null)node.kill('SIGTERM');await closed;await rm(dir,{recursive:true,force:true});});
  async function api(path,body) {
    const res=await fetch('http://127.0.0.1:'+port+'/api/'+path,{headers:{'X-Stillframe':token,'Content-Type':'application/json'},
      ...(body?{method:'POST',body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(5000)});
    return {status:res.status,s:await res.json()};
  }
  await eventually(async()=>{try{return (await api('status')).status===200;}catch{return false;}});
  const {s:first}=await api('open',{id:a.id});
  assert.equal(first.transcriptionReceipts,true);
  const frame=x=>({projectId:a.id,requestId:'1'.repeat(32),exportSlot:x,language:'auto'});
  const {s:reopened}=await api('open',{id:a.id});
  assert.notEqual(first.exportSlot,reopened.exportSlot);
  assert.equal((await api('transcribe',frame(first.exportSlot))).status,409);
  assert.equal((await api('transcribe',{requestId:'1'.repeat(32)})).status,400);
  const valid=frame(reopened.exportSlot);
  const {status,s:ack}=await api('transcribe',valid);
  assert.equal(status,200);assert.equal(ack.transcription.state,'running');
  assert.equal(ack.transcription.requestId,valid.requestId);
  assert.equal(ack.transcription.requestSlot,valid.exportSlot);
  assert.notEqual(ack.exportSlot,valid.exportSlot);
  let settled;
  await eventually(async()=>{
    const {s}=await api('status');
    if(s.transcription.state==='error') throw Error(s.transcription.message);
    if(s.transcription.state!=='done') return false;
    settled=s;return true;
  });
  assert.equal(settled.projectId,a.id);
  assert.equal(settled.transcription.requestId,valid.requestId);
  assert.equal(settled.transcription.requestSlot,valid.exportSlot);
  assert.deepEqual(settled.project.captions,[{start:.1,end:.4,text:'Synthetic receipt cue'}]);
  await eventually(async()=>!(await readdir(a.path)).some(x=>x.startsWith('.transcription-')));
  const saved=await readFile(join(a.path,'project.json'));
  const {s:other}=await api('open',{id:b.id});
  assert.equal((await api('transcribe',frame(other.exportSlot))).status,409);
  assert.equal((await api('transcribe',valid)).status,409);
  assert.equal((await api('status')).s.transcription.state,'idle');
  assert.deepEqual((await api('status')).s.project.captions,[]);
  assert.deepEqual(await readFile(join(a.path,'project.json')),saved);
});
