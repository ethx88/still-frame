import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {once} from 'node:events';
import {createServer} from 'node:net';
import {writeFile, readFile, readdir, rm} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {makeTemp, eventually} from './support.mjs';

const cwd=fileURLToPath(new URL('..',import.meta.url));
const preload=`
import fs from 'node:fs/promises';
import {syncBuiltinESMExports} from 'node:module';
const original=fs.rename;
fs.rename=async (src,dest) => {
  await original(src,dest);
  if (dest.split('/').at(-1).startsWith('.render-')) {
    // Deterministically deliver the shutdown callback after the snapshot
    // reaches disk but before the pending request can resume.
    process.emit('SIGTERM');
  }
};
syncBuiltinESMExports();
`;
const standIn=`
import pathlib, sys
pathlib.Path(sys.argv[sys.argv.index("--output")+1]).write_bytes(b"child started after shutdown")
`;
for (const operation of ['export','preview']) {
  test('does not start '+operation+' when closing during snapshot write',{timeout:18000},async t=>{
    const dir=await makeTemp();
    const gate=join(dir,'quit-on-snapshot.mjs'), renderer=join(dir,'render.py');
    await writeFile(gate,preload); await writeFile(renderer,standIn);
    const reserve=createServer();
    reserve.listen(0,'127.0.0.1');
    await once(reserve,'listening');
    const {port}=reserve.address();
    await new Promise(resolve=>reserve.close(resolve));
    const token=randomBytes(32).toString('hex');
    const projects=join(dir,'projects');
    const p=spawn(process.execPath,['--import',gate,'bridge.mjs'],{cwd,
      env:{...process.env,STILLFRAME_TOKEN:token,STILLFRAME_PORT:String(port),
        STILLFRAME_DATA:projects,STILLFRAME_RENDERER:renderer},stdio:'ignore'});
    const closed=once(p,'close');
    t.after(async()=>{
      if(p.exitCode===null && p.signalCode===null) p.kill('SIGKILL');
      await closed;
      await rm(dir,{recursive:true,force:true});
    });
    const call=(path,data)=>fetch('http://127.0.0.1:'+port+'/api/'+path,
      {headers:{'X-Stillframe':token,'Content-Type':'application/json',Connection:'close'},
        ...(data?{method:'POST',body:JSON.stringify(data)}:{}),signal:AbortSignal.timeout(4000)});
    await eventually(async()=>{try {return (await call('status')).ok;} catch {return false;}});
    const opened=await call('demo',{});
    assert.equal(opened.status,200);
    const {projectId}=await opened.json();
    assert.ok(projectId);
    const projectDir=join(projects,projectId);
    const previous=join(projectDir,'Existing export.mp4');
    await writeFile(previous,'existing synthetic export');
    const before=new Map();
    for (const name of await readdir(projectDir)) before.set(name,await readFile(join(projectDir,name)));
    const aborted=await call(operation,{kind:'mp4',width:160,height:90});
    await aborted.json();
    assert.deepEqual(await closed,[0,null]);
    assert.equal(aborted.status,503);
    assert.deepEqual((await readdir(projectDir)).sort(),[...before.keys()].sort());
    for (const [name,bytes] of before) assert.deepEqual(await readFile(join(projectDir,name)),bytes,name);
  });
}
