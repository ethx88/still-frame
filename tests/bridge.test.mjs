import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import { makeTemp, eventually } from './support.mjs';
import { createServer } from 'node:net';
import { rm, writeFile, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const cwd = fileURLToPath(new URL('..',import.meta.url));
async function freePort() {
  const s=createServer();
  s.listen(0,'127.0.0.1');
  await once(s,'listening');
  const {port}=s.address();
  await new Promise((resolve,reject) => s.close(e => e ? reject(e) : resolve()));
  return port;
}
const helper = `#!/usr/bin/env node
const {writeFileSync,copyFileSync} = require('node:fs');
const {join}=require('node:path');
const args=process.argv.slice(2);
if(args[0]==='list'){
  console.log(JSON.stringify({displays:[{id:1,name:'Test display',width:320,height:180}],windows:[],microphones:[],cameras:[]}));
} else {
  const dir=args[args.indexOf('--output')+1];
  console.log(JSON.stringify({status:'recording'}));
  process.stdin.resume();
  process.stdin.on('end',()=>{
    copyFileSync(process.env.STILLFRAME_TEST_SOURCE,join(dir,'screen.mov'));
    writeFileSync(join(dir,'events.json'),JSON.stringify({width:320,height:180,duration:2,events:[{t:0.8,x:0.5,y:0.5,kind:'click'}]}));
    console.log(JSON.stringify({status:'warning',message:'Optional track unavailable.'}));
    console.log(JSON.stringify({status:'finished',duration:2}));
  });
}
`;

test('authenticated local bridge: capture protocol, edit, reopen, and render', {timeout:90000}, async t => {
  const canRender = process.env.STILLFRAME_TEST_SKIP_RENDER !== '1' && spawnSync('ffmpeg',['-version'],{stdio:'ignore'}).status === 0;
  const tmp=await makeTemp();
  t.after(() => rm(tmp,{recursive:true,force:true}));
  const fake=join(tmp,'capture'), source=join(tmp,'sample.mov');
  await writeFile(fake,helper,{mode:0o700});
  if (canRender) {
    const gen=spawnSync('ffmpeg',['-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=24:duration=2','-c:v','libx264','-pix_fmt','yuv420p',source]);
    assert.equal(gen.status,0,gen.stderr?.toString());
  } else await writeFile(source,'fixture media');
  const port = await freePort(), token=randomBytes(32).toString('hex'), origin='http://127.0.0.1:'+port;
  const p=spawn(process.execPath,['bridge.mjs'],{cwd,env:{...process.env,STILLFRAME_PORT:String(port),STILLFRAME_TOKEN:token,STILLFRAME_DATA:join(tmp,'projects'),STILLFRAME_CAPTURE:fake,STILLFRAME_TEST_SOURCE:source},stdio:['ignore','pipe','pipe']});
  let stderr='';
  p.stderr.on('data',b=>{stderr += b;});
  t.after(async () => {
    if (p.exitCode === null && p.signalCode === null) { p.kill(); await once(p,'close'); }
  });
  const auth = {'X-Stillframe':token};
  async function api(route, data) {
    const r=await fetch(origin+'/api/'+route,data === undefined ? {headers:auth} :
      {method:'POST',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify(data)});
    const json=await r.json();
    assert.ok(r.ok,route+': '+JSON.stringify(json));
    return json;
  }
  await eventually(async () => {
    if (p.exitCode !== null) throw Error(stderr);
    try {return (await api('status')).phase === 'idle';} catch {return false;}
  });
  assert.equal((await fetch(origin+'/api/status')).status,403);
  assert.equal((await fetch(origin+'/api/status',{headers:{...auth,origin:'https://example.org'}})).status,403);
  assert.equal((await api('sources')).displays[0].id,1);
  const invalid=await fetch(origin+'/api/start',{method:'POST',headers:{...auth,'content-type':'application/json'},body:JSON.stringify({display:1,region:[-5,0,100,100]})});
  assert.equal(invalid.status,400);
  assert.equal((await api('start',{display:1})).phase,'starting');
  await eventually(async () => (await api('status')).phase === 'recording');
  assert.equal((await api('stop',{})).phase,'stopping');
  const s=await eventually(async () => {
    const v=await api('status');
    if (v.phase === 'error') throw Error(v.error);
    return v.phase === 'editing' && v;
  });
  assert.equal(s.project.duration,2);
  assert.equal(s.warning,'Optional track unavailable.');
  assert.equal((await fetch(s.sourceUrl.replace(token,'invalid'))).status,403);
  const bytes=await fetch(s.sourceUrl,{headers:{Range:'bytes=0-6'}});
  assert.equal(bytes.status,206);
  assert.equal((await bytes.arrayBuffer()).byteLength,7);
  const edited={...s.project, segments:[{start:0.1,end:1.6,rate:1}],style:{...s.project.style,background:'#111827'}};
  const saved=await api('project',{project:edited,projectId:s.projectId});
  assert.deepEqual(saved.project.segments,edited.segments);
  const rejectAsset=await fetch(origin+'/api/project',{method:'POST',headers:{...auth,'content-type':'application/json'},body:JSON.stringify({project:{...edited,screen:'../../etc/passwd'}})});
  assert.equal(rejectAsset.status,400);
  assert.equal((await api('projects')).projects[0].id,s.projectId);
  assert.equal((await api('open',{id:s.projectId})).project.style.background,'#111827');
  assert.ok(Array.isArray((await api('autozooms',{})).project.zooms));
  const withCaption=await api('captions/import',{srt:'1\n00:00:00,250 --> 00:00:01,400\nXin chào Việt Nam!\n'});
  assert.equal(withCaption.project.captions[0].text,'Xin chào Việt Nam!');
  const captionFile=await api('captions/export',{});
  assert.match(await readFile(captionFile.path,'utf8'),/00:00:00,150 --> 00:00:01,300/);
  const demo=await api('demo',{});
  assert.equal(demo.project.duration,5);
  assert.match(demo.project.title,/synthetic/);
  assert.ok(demo.project.zooms.length>=2);
  assert.equal((await api('open',{id:s.projectId})).project.captions[0].text,'Xin chào Việt Nam!');
  if (!canRender) { t.diagnostic('Skipping preview/export (FFmpeg unavailable or disabled for this run)'); return; }
  assert.equal((await api('preview',{width:320,height:180,fps:12})).preview.state,'running');
  const preview=await eventually(async () => {
    const {preview}=await api('status');
    if(preview.state==='error')throw Error(preview.message);
    return preview.state==='done' && preview;
  },35000);
  assert.equal((await fetch(preview.url,{method:'HEAD'})).status,200);
  const current=await api('project');
  assert.equal((await api('project',current)).preview.url,preview.url,'unchanged autosave does not invalidate preview');
  const next={...current.project,style:{...current.project.style,padding:.1}};
  assert.equal((await api('project',{...current,project:next})).preview.state,'idle');
  assert.equal((await fetch(preview.url,{method:'HEAD'})).status,404);
  assert.equal((await api('export',{kind:'gif',width:320,height:180,fps:10})).export.state,'running');
  const result=await eventually(async () => {
    const {export:job}=await api('status');
    if(job.state==='error')throw Error(job.message);
    return job.state==='done' && job;
  },35000);
  assert.match((await readFile(result.path)).subarray(0,6).toString(),/^GIF8[79]a$/);
  const invalidCodec=await fetch(origin+'/api/export',{method:'POST',headers:{...auth,'content-type':'application/json'},
    body:JSON.stringify({kind:'gif',codec:'hevc'})});
  assert.equal(invalidCodec.status,400);
  const exportSlot=(await api('status')).exportSlot;
  assert.match(exportSlot,/^[a-f0-9]{32}$/);
  const options={kind:'mp4',codec:'h264',quality:'draft',width:320,height:180,fps:30,
    projectId:s.projectId,requestId:'a'.repeat(32),exportSlot};
  const rawExport=input=>fetch(origin+'/api/export',{method:'POST',headers:{...auth,'content-type':'application/json'},body:JSON.stringify(input)});
  assert.equal((await rawExport({...options,requestId:'not-a-receipt'})).status,400);
  assert.equal((await rawExport({...options,projectId:demo.projectId})).status,409);
  assert.equal((await rawExport({...options,exportSlot:'b'.repeat(32)})).status,409);
  assert.equal((await api('status')).exportSlot,exportSlot,'rejection leaves slot available');
  const job=await api('export',options);
  assert.notEqual(job.exportSlot,exportSlot);
  assert.equal(job.export.requestId,options.requestId);
  assert.equal(job.export.requestSlot,exportSlot);
  assert.equal((await rawExport({...options,requestId:'c'.repeat(32)})).status,409);
  assert.equal(job.export.state,'running');
  const encoding=await eventually(async()=>{
    const {export:task}=await api('status');
    if(task.state==='error') throw Error(task.message);
    return task.state==='done' && task;
  },35000);
  assert.equal(encoding.requestId,options.requestId);
  assert.equal(encoding.requestSlot,exportSlot);
  assert.equal((await rawExport(options)).status,409,'replay after done must not create another file');
  const reopened=await api('open',{id:s.projectId});
  assert.equal(reopened.export.state,'idle');
  assert.notEqual(reopened.exportSlot,job.exportSlot);
  assert.equal((await rawExport({...options,exportSlot:job.exportSlot})).status,409,'stale even after reopening the same project');
  const changed=await api('project',{project:{...reopened.project,title:'Updated export fixture'},projectId:s.projectId});
  assert.notEqual(changed.exportSlot,reopened.exportSlot);
  assert.equal((await rawExport({...options,exportSlot:reopened.exportSlot})).status,409,'stale after a project save');
  assert.equal(encoding.codec,'h264');
  assert.equal(encoding.quality,'draft');
  assert.ok(encoding.elapsedMs>0);
  assert.ok((await readFile(encoding.path)).subarray(4,8).toString()==='ftyp');
});
