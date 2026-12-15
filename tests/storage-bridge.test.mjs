import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn, spawnSync} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {once} from 'node:events';
import {createServer} from 'node:net';
import {writeFile, readFile, readdir, rm} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {makeTemp,eventually} from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));
const intercept=`
import fs from 'node:fs/promises';
import {syncBuiltinESMExports} from 'node:module';
const original=fs.writeFile;
fs.writeFile=async (path, contents, options) => {
  const name=String(path).split('/').at(-1);
  if (/^(project\\.json|\\.render-[a-f0-9]+\\.json)\\.[a-f0-9]+\\.tmp$/.test(name)) {
    const active=await fs.readFile(process.env.STILLFRAME_TEST_STORAGE_FLAG,'utf8').catch(()=>null);
    const [match,code]=active?.split(':') || [];
    if (match && name.startsWith(match)) {
      await original(path,'incomplete synthetic write',options);
      throw Object.assign(new Error('Synthetic partial write: '+path),{code});
    }
  }
  return original(path,contents,options);
};
syncBuiltinESMExports();
`;

test('disk full during project save or export setup leaves retryable state',{timeout:40000},async t=>{
  const dir=await makeTemp(), projects=join(dir,'projects'), flag=join(dir,'disk-full');
  const hook=join(dir,'fault.mjs');
  await writeFile(hook,intercept);
  const reserve=createServer();
  reserve.listen(0,'127.0.0.1');
  await once(reserve,'listening');
  const {port}=reserve.address();
  await new Promise(resolve=>reserve.close(resolve));
  const token=randomBytes(32).toString('hex');
  const p=spawn(process.execPath,['--import',hook,'bridge.mjs'],{
    cwd,env:{...process.env,STILLFRAME_TOKEN:token,STILLFRAME_PORT:String(port),STILLFRAME_DATA:projects,
      STILLFRAME_TEST_STORAGE_FLAG:flag},stdio:'ignore',
  });
  const closed=once(p,'close');
  t.after(async()=>{
    if (p.exitCode===null && p.signalCode===null) p.kill('SIGTERM');
    await closed;
    await rm(dir,{recursive:true,force:true});
  });
  async function call(path,data) {
    const r=await fetch('http://127.0.0.1:'+port+'/api/'+path,{
      headers:{'X-Stillframe':token,'Content-Type':'application/json',Connection:'close'},
      ...(data?{method:'POST',body:JSON.stringify(data)}:{}),signal:AbortSignal.timeout(5000),
    });
    return {status:r.status,body:await r.json()};
  }
  await eventually(async()=>{try {return (await call('status')).status===200;} catch {return false;}});
  const {status,body:opened}=await call('demo',{});
  assert.equal(status,200);
  assert.ok(opened.projectId);
  const projectDir=join(projects,opened.projectId);
  const previous=join(projectDir,'Existing synthetic export.mp4');
  await writeFile(previous,'existing synthetic output');
  const canRender=process.env.STILLFRAME_TEST_SKIP_RENDER!=='1'&&spawnSync('ffmpeg',['-version'],{stdio:'ignore'}).status===0;
  if(canRender) {
    assert.equal((await call('preview',{width:160,height:90})).status,200);
    await eventually(async()=>{
      const job=(await call('status')).body.preview;
      if (job.state==='error') throw Error(job.message);
      return job.state==='done';
    },18000);
  }
  const established=(await call('status')).body;
  const before=new Map();
  for (const name of await readdir(projectDir)) before.set(name,await readFile(join(projectDir,name)));
  const edit={projectId:opened.projectId,project:{...opened.project,style:{...opened.project.style,background:'#123456'}}};
  const exportArgs={kind:'mp4',width:160,height:90};
  const aborts=[];
  for (const [which,route,data] of [['project.json:ENOSPC','project',edit],['.render-:ENOSPC','export',exportArgs],
    ['project.json:EDQUOT','project',edit]]) {
    await writeFile(flag,which);
    aborts.push(await call(route,data));
    const state=(await call('status')).body;
    assert.deepEqual(state.project,established.project);
    assert.deepEqual(state.preview,established.preview);
    assert.deepEqual(state.export,established.export);
    assert.deepEqual((await readdir(projectDir)).sort(),[...before.keys()].sort());
    for (const [name,contents] of before) assert.deepEqual(await readFile(join(projectDir,name)),contents,name);
  }
  await writeFile(flag,'.render-:ENOSPC');
  const exportSlot=(await call('status')).body.exportSlot, requestId='9'.repeat(32);
  const request={...exportArgs,projectId:opened.projectId,exportSlot,requestId};
  const rejected=await call('export',request);
  assert.deepEqual(rejected,aborts[1]);
  const failed=(await call('status')).body;
  assert.notEqual(failed.exportSlot,exportSlot);
  assert.deepEqual(failed.export,{state:'error',requestId,requestSlot:exportSlot,message:rejected.body.error});
  assert.deepEqual(failed.project,established.project);
  assert.deepEqual(failed.preview,established.preview);
  assert.deepEqual((await readdir(projectDir)).sort(),[...before.keys()].sort());
  for (const [name,contents] of before) assert.deepEqual(await readFile(join(projectDir,name)),contents,name);
  await rm(flag);
  assert.equal((await call('export',request)).status,409,'the failed slot is still retired');
  const retried=await call('project',edit);
  assert.equal(retried.status,200);
  assert.equal(retried.body.project.style.background,'#123456');
  assert.equal(retried.body.preview.state,'idle');
  if(canRender) {
    assert.equal((await call('export',exportArgs)).status,200);
    await eventually(async()=>{
      const job=(await call('status')).body.export;
      if (job.state==='error') throw Error(job.message);
      return job.state==='done';
    },18000);
  }
  assert.equal(await readFile(previous,'utf8'),'existing synthetic output');
  assert.deepEqual(aborts,Array(3).fill({status:507,body:{error:'Not enough storage to save. Free some space and try again.'}}));
});
