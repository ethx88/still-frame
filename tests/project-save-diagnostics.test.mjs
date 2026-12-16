import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {once} from 'node:events';
import {createServer} from 'node:net';
import {mkdir, readFile, readdir, rename, rm, rmdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {makeTemp,eventually} from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));
const conflicting='A folder named project.json blocks this save. Keep Stillframe open, move that folder out of this project, then click Save again.';
const unknown="Stillframe couldn't save these changes. Keep Stillframe open, check access to the project folder, then click Save again.";
const fault=`
import fs from 'node:fs/promises';
import {syncBuiltinESMExports} from 'node:module';
const rename=fs.rename;
fs.rename=async (source,dest) => {
  if (String(dest).endsWith('/project.json') && (await fs.readFile(process.env.STILLFRAME_TEST_SAVE_FLAG,'utf8').catch(()=>null))==='EIO') {
    throw Object.assign(new Error('Synthetic unknown disk error: '+source+' -> '+dest),{code:'EIO',syscall:'rename',path:source,dest});
  }
  return rename(source,dest);
};
syncBuiltinESMExports();
`;

test('blocked direct project writes give safe retry guidance without committing changes',{timeout:15000},async t=>{
  const dir=await makeTemp(), data=join(dir,'projects'), hook=join(dir,'fault.mjs'), flag=join(dir,'disk-fault');
  await writeFile(hook,fault);
  const socket=createServer();
  socket.listen(0,'127.0.0.1');await once(socket,'listening');
  const {port}=socket.address();await new Promise(resolve=>socket.close(resolve));
  const token=randomBytes(32).toString('hex');
  const proc=spawn(process.execPath,['--import',hook,'bridge.mjs'],{cwd,env:{...process.env,STILLFRAME_TOKEN:token,
    STILLFRAME_PORT:String(port),STILLFRAME_DATA:data,STILLFRAME_TEST_SAVE_FLAG:flag},stdio:'ignore'});
  const closed=once(proc,'close');
  t.after(async()=>{if(proc.exitCode===null&&proc.signalCode===null)proc.kill('SIGTERM');await closed;await rm(dir,{recursive:true,force:true});});
  async function request(path,body) {
    const res=await fetch('http://127.0.0.1:'+port+'/api/'+path,{headers:{'X-Stillframe':token,'Content-Type':'application/json'},
      ...(body?{method:'POST',body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(5000)});
    return {status:res.status,s:await res.json()};
  }
  await eventually(async()=>{try{return (await request('status')).status===200;}catch{return false;}});
  const {s:initial}=await request('demo',{});
  const dirP=join(data,initial.projectId),file=join(dirP,'project.json'),backup=join(dirP,'known-good.json');
  const initialBytes=await readFile(file);
  const edit={projectId:initial.projectId,project:{...initial.project,style:{...initial.project.style,padding:.13}}};
  const title={projectId:initial.projectId,title:'Saved after the blocker was moved'};
  const pairs=[['project',edit],['project-title',title]];
  let state;
  async function unchanged() {
    state=(await request('status')).s;
    assert.deepEqual(state.project,initial.project);
    assert.equal(state.exportSlot,initial.exportSlot);
    assert.deepEqual(state.preview,initial.preview);
    assert.deepEqual(state.export,initial.export);
    assert.ok(!(await readdir(dirP)).some(x=>x.endsWith('.tmp')));
  }
  await rename(file,backup);await mkdir(file);
  try {
    for (const [path,body] of pairs) {
      assert.deepEqual(await request(path,body),{status:500,s:{error:conflicting}});
      await unchanged();
      assert.deepEqual(await readFile(backup),initialBytes);
      assert.deepEqual(await readdir(file),[]);
    }
    assert.equal((await request('project-title',{...title,projectId:'other-project'})).status,409);
  } finally {await rmdir(file);await rename(backup,file);}
  await writeFile(flag,'EIO');
  for (const [path,body] of pairs) {
    assert.deepEqual(await request(path,body),{status:500,s:{error:unknown}});
    await unchanged();
    assert.deepEqual(await readFile(file),initialBytes);
  }
  const rejected=await request('project',{...edit,project:{...edit.project,duration:edit.project.duration+1}});
  assert.deepEqual(rejected,{status:400,s:{error:'Recorded source duration is immutable.'}});
  await rm(flag);
  assert.equal((await request('project',edit)).status,200);
  assert.equal((await request('project-title',title)).status,200);
  const saved=JSON.parse(await readFile(file,'utf8'));
  assert.deepEqual(saved,{...edit.project,title:title.title});
});
