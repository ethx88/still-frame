// Defensive regression for a post-Stop project manifest storage failure.
// All recording media is synthetic; never authorize the macOS Capture helper.
import assert from 'node:assert/strict';
import {createHash,randomBytes} from 'node:crypto';
import {spawn,execFileSync} from 'node:child_process';
import {once} from 'node:events';
import {createServer} from 'node:net';
import {readFile,writeFile,mkdir,mkdtemp,readdir,stat,rm} from 'node:fs/promises';
import {dirname,join,resolve,basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import {tmpdir} from 'node:os';
import test from 'node:test';

test('post-Stop manifest storage errors name only the retained new capture', {timeout:90000}, async t=>{
const SRC=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const ROOT=await mkdtemp(join(tmpdir(),'stillframe-capture-storage-'));
t.after(()=>rm(ROOT,{recursive:true,force:true}));
const fixture=join(ROOT,'synthetic-source.mov');
const sideText=JSON.stringify({width:320,height:180,duration:1,events:[]});
execFileSync('ffmpeg',['-nostdin','-hide_banner','-loglevel','error','-y','-f','lavfi','-i',
 'testsrc2=size=320x180:rate=60:duration=1','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-bf','0',fixture]);
const hash=b=>createHash('sha256').update(b).digest('hex');
const fixtureSha=hash(await readFile(fixture));
const helper=join(ROOT,'synthetic-helper.cjs'), hook=join(ROOT,'inject-test-only.mjs');
await writeFile(helper,[
 '#!/usr/bin/env node',
 "const {copyFileSync,writeFileSync}=require('node:fs');",
 "const {join}=require('node:path');",
 "const mode=process.env.QA_VARIANT;",
 "const args=process.argv.slice(2);",
 "const send=x=>console.log(JSON.stringify(x));",
 "if(args[0]==='list'){send({displays:[{id:7,name:'Synthetic display',width:320,height:180}],windows:[],microphones:[],cameras:[]});}",
 "else {const dest=args[args.indexOf('--output')+1];",
 "send({status:'recording'});process.stdin.resume();",
 "let received='';process.stdin.on('data',x=>{received+=x});",
 "process.stdin.on('end',()=>{",
 " if(received!=='STOP\\n'){send({status:'error',message:'Synthetic helper did not receive STOP.'});process.exitCode=2;return;}",
 " copyFileSync(process.env.QA_FIXTURE,join(dest,'screen.mov'));",
 " if(mode!=='missing-events')writeFileSync(join(dest,'events.json'),process.env.QA_SIDE_TEXT,{flag:'wx'});",
 " if(mode==='helper-error'){send({status:'error',message:'Synthetic helper did not finalize.'});process.exitCode=9;return;}",
 " send({status:'finished',duration:1});",
 "});}",
 ].join('\n')+'\n',{mode:0o700});
await writeFile(hook,[
 "import assert from 'node:assert/strict';",
 "import fs from 'node:fs/promises';",
 "import {syncBuiltinESMExports} from 'node:module';",
 "import {basename,dirname,isAbsolute,resolve} from 'node:path';",
 "import {pathToFileURL} from 'node:url';",
 "const base=process.env.QA_DIR, flag=process.env.QA_PLAN, hit=process.env.QA_HIT;",
 "const orig=fs.writeFile;let fired=false;",
 "const uuid=/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;",
 "const tmp=/^project\\.json\\.[0-9a-f]{16}\\.tmp$/;",
 "fs.writeFile=async function(p,...args){",
 " if(!fired&&typeof p==='string'&&isAbsolute(p)&&p===resolve(p)&&tmp.test(basename(p))){",
 "  let plan;try{plan=JSON.parse(await fs.readFile(flag,'utf8'));}catch(e){if(e.code!=='ENOENT')throw e;}",
 "  const dir=dirname(p);",
 "  if(plan&&dir===plan.dir&&dirname(dir)===base&&uuid.test(basename(dir))&&['ENOSPC','EDQUOT'].includes(plan.code)){",
 "   fired=true;",
 "   await orig(hit,JSON.stringify({code:plan.code,count:1,name:basename(p),dirKey:basename(dir)}),{flag:'wx'});",
 "   throw Object.assign(new Error('Synthetic storage fault scoped to B manifest'),{code:plan.code});",
 "  }",
 " }",
 " return orig.call(fs,p,...args);",
 "};",
 "syncBuiltinESMExports();",
 "assert.equal((await import('node:fs/promises')).writeFile,fs.writeFile);",
 "assert.notEqual(fs.writeFile,orig);",
 "await orig(process.env.QA_SYNC,'named export synchronized\\n',{flag:'wx'});",
 "await import(pathToFileURL(process.env.QA_BRIDGE).href);",
 ].join('\n')+'\n');
async function freePort(){
 const s=createServer();s.listen(0,'127.0.0.1');await once(s,'listening');
 const p=s.address().port;await new Promise((yes,no)=>s.close(e=>e?no(e):yes()));return p;
}
async function until(ok){
 const limit=Date.now()+12000;while(Date.now()<limit){const x=await ok();if(x)return x;await sleep(32);}
 throw new Error('expected authenticated state did not appear');
}
const fileExists=async f=>{try{return (await stat(f)).isFile();}catch(e){if(e.code==='ENOENT')return false;throw e;}};
const tree=async d=>Object.fromEntries(await Promise.all((await readdir(d)).sort().map(async k=>[k,hash(await readFile(join(d,k)))])));
async function scenario(variant){
 const D=join(ROOT,variant), data=join(D,'data');await mkdir(D);await mkdir(data);
 const flag=join(D,'plan.json'), hit=join(D,'hit.json'), sync=join(D,'sync.txt');
 const token=randomBytes(32).toString('hex'), port=await freePort(), addr='http://127.0.0.1:'+port;
 const child=spawn(process.execPath,[hook],{cwd:SRC,env:{
 ...process.env,STILLFRAME_PORT:String(port),STILLFRAME_TOKEN:token,STILLFRAME_DATA:data,
 STILLFRAME_CAPTURE:helper,QA_VARIANT:variant,QA_FIXTURE:fixture,QA_SIDE_TEXT:sideText,
 QA_DIR:data,QA_PLAN:flag,QA_HIT:hit,QA_SYNC:sync,QA_BRIDGE:join(SRC,'bridge.mjs')
 },stdio:['ignore','ignore','pipe']});
 let error=''; child.stderr.on('data',b=>{error=(error+b).slice(-2000)});const closed=once(child,'close');
 async function rq(p,body){
  const r=await fetch(addr+'/api/'+p,{
   signal:AbortSignal.timeout(3500),
   headers:{'x-stillframe':token,'Content-Type':'application/json'},
   ...(body===undefined?{}:{method:'POST',body:JSON.stringify(body)})
  });return {code:r.status,body:await r.json()};
 }
 const call=async (p,b)=>{const x=await rq(p,b);assert.equal(x.code,200,p);return x.body;};
 try {
  await until(async()=>{if(child.exitCode!==null)throw Error('bridge bootstrap failed: '+error.replaceAll(token,'…'));try{return (await call('status')).phase==='idle';}catch{return false;}});
  assert.equal(await readFile(sync,'utf8'),'named export synchronized\n');
  assert.equal((await fetch(addr+'/api/status')).status,403);
  const a=await call('demo',{});
  assert.equal(a.phase,'editing');assert.match(a.projectId,/^[0-9a-f-]{36}$/i);
  const aDir=join(data,a.projectId), aBefore=await tree(aDir);
  assert.notEqual(aBefore['screen.mov'],fixtureSha);
  assert.equal((await call('start',{display:7,fps:60,systemAudio:false})).phase,'starting');
  const recording=await until(async()=>{const s=await call('status');return s.phase==='recording'&&s;});
  assert.equal(recording.projectId,a.projectId);
  const [bId]= (await readdir(data)).filter(id=>id!==a.projectId);
  assert.match(bId,/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i);
  const bDir=join(data,bId);
  const fault=['ENOSPC','EDQUOT'].includes(variant);
  if(fault) await writeFile(flag,JSON.stringify({dir:bDir,code:variant}),{flag:'wx'});
  assert.equal((await call('stop',{})).phase,'stopping');
  const ended=await until(async()=>{const s=await call('status');return ['error','editing'].includes(s.phase)&&s;});
  assert.deepEqual(await tree(aDir),aBefore);
  assert.equal(hash(await readFile(join(bDir,'screen.mov'))),fixtureSha);
  const video=join(bDir,'screen.mov');
  execFileSync('ffmpeg',['-nostdin','-hide_banner','-loglevel','error','-xerror','-i',video,'-map','0:v:0','-f','null','-']);
  const f=JSON.parse(execFileSync('ffprobe',['-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames','-of','json',video]));
  assert.equal(Number(f.streams[0].nb_read_frames),60);
  if(variant==='missing-events')assert.equal(await fileExists(join(bDir,'events.json')),false);
  else assert.equal(await readFile(join(bDir,'events.json'),'utf8'),sideText);
  const manifest=await fileExists(join(bDir,'project.json'));
  assert.equal(manifest,variant==='success');
  assert.equal((await readdir(bDir)).some(x=>x.endsWith('.tmp')),false);
  const entries=(await call('projects')).projects;
  assert(entries.some(x=>x.id===a.projectId));
  assert.equal(entries.some(x=>x.id===bId),manifest);
  if(manifest){
   assert.equal(ended.phase,'editing');assert.equal(ended.projectId,bId);assert.equal(ended.error,null);
   assert.equal((await call('open',{id:bId})).projectId,bId);
  } else {
   assert.equal(ended.phase,'error');assert.equal(ended.projectId,a.projectId);assert.equal(ended.sourceUrl,a.sourceUrl);
   assert.deepEqual(ended.project,a.project);
   assert.equal((await rq('open',{id:bId})).code,404);
   assert(!ended.error.includes(token));
   if(fault){
    const report=JSON.parse(await readFile(hit,'utf8'));
    assert.deepEqual([report.code,report.count,report.dirKey],[variant,1,bId]);
    assert.match(report.name,/^project\.json\.[0-9a-f]{16}\.tmp$/);
    assert(ended.error.startsWith('Not enough storage to create an editing project.'));
    assert(ended.error.includes(bId)&&!ended.error.includes(a.projectId)&&!ended.error.includes(bDir)&&!ended.error.includes('/media/'));
    assert(!/try again|start again|exported|is ready/i.test(ended.error));
   } else {
    assert.equal(await fileExists(hit),false);
    assert(!ended.error.includes('create an editing project')&&!ended.error.includes('Original files were left'));
    if(variant==='helper-error')assert.equal(ended.error,'Synthetic helper did not finalize.');
    else assert.match(ended.error,/ENOENT/);
   }
  }
  if(!fault)assert.equal(await fileExists(hit),false);

 } finally {
  if(child.exitCode===null&&child.signalCode===null)child.kill();
  await closed;
 }
}
for(const spec of ['ENOSPC','EDQUOT','success','helper-error','missing-events']) await scenario(spec);
});
