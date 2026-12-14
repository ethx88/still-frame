import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import { createServer } from 'node:net';
import { mkdir, readdir, readFile, rm, stat, utimes, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { makeTemp, eventually } from './support.mjs';

// Test process only: count in-flight reads and force completion out of order.
const traceReads = `
import fs from 'node:fs/promises';
import {appendFileSync} from 'node:fs';
import {syncBuiltinESMExports} from 'node:module';
import {dirname,basename} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
const read=fs.readFile;
let active=0, release;
const ready=new Promise(resolve=>{release=resolve;});
fs.readFile=async (file,...args) => {
  if (typeof file!=='string' || basename(file)!=='project.json') return read(file,...args);
  const id=basename(dirname(file));
  appendFileSync(process.env.TEST_TRACE,'start '+(++active)+' '+id+'\\n');
  try {
    if (id===process.env.TEST_SLOW_ID) await Promise.race([ready,delay(2000,undefined,{ref:false})]);
    return await read(file,...args);
  } finally {
    if (id===process.env.TEST_EARLY_ID) release();
    appendFileSync(process.env.TEST_TRACE,'end '+(--active)+' '+id+'\\n');
  }
};
syncBuiltinESMExports();
`;

test('project list preserves ties and fresh metadata, skips bad files and bounds reads per request',
  {timeout:30000}, async t => {
  const dir=await makeTemp(), data=join(dir,'data'), hook=join(dir,'reads.mjs'), trace=join(dir,'trace');
  await mkdir(data);
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const key=i=>'a5000000-0000-4000-9000-'+String(i).padStart(12,'0');
  const path=id=>join(data,id,'project.json');
  const valid=new Map();
  const write=async (id,value,seconds=1767225600) => {
    await mkdir(join(data,id),{recursive:true});
    await writeFile(path(id),JSON.stringify(value));
    await utimes(path(id),seconds,seconds);
  };
  const sample={screen:'screen.mov',duration:12,segments:[{start:0,end:12,rate:1}]};
  for (let i=0;i<14;i++) {
    const id=i===13?key(i).toUpperCase():key(i);
    const project={...sample,title:i===0?42:i===1?'':'Ví dụ '+i+' 🎬'};
    await write(id,project);
    valid.set(id,project);
  }
  const order=(await readdir(data,{withFileTypes:true})).map(e=>e.name);
  await write(key(21),{...sample,screen:'unexpected.mov'});
  await write(key(22),{...sample,captions:[{start:0,end:13,text:'Too late'}]});
  await write(key(23),sample);
  await writeFile(path(key(23)),'{');
  await mkdir(join(data,key(24)));
  await write('not-an-id',sample);
  await writeFile(join(data,key(25)),'not a directory');

  const expected=async () => {
    const projects=[];
    for (const {name:id} of await readdir(data,{withFileTypes:true})) {
      if (!valid.has(id)) continue;
      const {duration,title}=valid.get(id);
      projects.push({id,updatedAt:(await stat(path(id))).mtime.toISOString(),duration,
        ...(typeof title==='string'?{title}:{})});
    }
    return {projects:projects.sort((a,b)=>b.updatedAt.localeCompare(a.updatedAt))};
  };
  const reserve=createServer();
  reserve.listen(0,'127.0.0.1');
  await once(reserve,'listening');
  const {port}=reserve.address();
  await new Promise(resolve=>reserve.close(resolve));
  const token=randomBytes(32).toString('hex');
  await writeFile(hook,traceReads);
  const p=spawn(process.execPath,['--import',pathToFileURL(hook).href,'bridge.mjs'],{
    cwd:fileURLToPath(new URL('..',import.meta.url)),stdio:'ignore',
    env:{...process.env,STILLFRAME_TOKEN:token,STILLFRAME_PORT:String(port),STILLFRAME_DATA:data,
      TEST_TRACE:trace,TEST_SLOW_ID:order[1],TEST_EARLY_ID:order[2]}
  });
  const closed=once(p,'close');
  t.after(async()=>{
    if (p.exitCode===null && p.signalCode===null) p.kill('SIGTERM');
    await closed;
  });
  const get=async (route='projects') => {
    const r=await fetch('http://127.0.0.1:'+port+'/api/'+route,{
      headers:{'X-Stillframe':token,Connection:'close'},signal:AbortSignal.timeout(6000)});
    assert.equal(r.status,200);
    return r.json();
  };
  await eventually(async()=>{try{return (await get('status')).phase==='idle';}catch{return false;}});
  const log=async()=> (await readFile(trace,'utf8')).trim().split('\n').map(line=>line.split(' '));
  const peak=async()=>Math.max(...(await log()).map(parts=>Number(parts[1])));
  assert.deepEqual(await get(),await expected());
  assert.equal(await peak(),2);
  const completed=(await log()).filter(parts=>parts[0]==='end').map(parts=>parts[2]);
  assert.ok(completed.indexOf(order[2]) < completed.indexOf(order[1]));

  // Replace one project and repair one broken file without restarting.
  const changed={...sample,title:'Renamed',duration:18};
  await write(order[3],changed,1767225620);
  valid.set(order[3],changed);
  await write(key(23),sample,1767225630);
  valid.set(key(23),sample);
  await writeFile(trace,'');
  const fresh=await expected();
  assert.deepEqual(await Promise.all([get(),get()]),[fresh,fresh]);
  assert.ok(await peak()<=4);
  assert.equal((await get('status')).project,null);
});
