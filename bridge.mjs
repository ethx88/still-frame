import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { randomBytes, randomUUID, timingSafeEqual } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, copyFile, readFile, writeFile, rename, rm, readdir, lstat, stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import { formatEditedSrt, parseSrt, SrtTimingConflict } from './subtitles.mjs';
import { createSourceMotion } from './Core/source-motion.mjs';
import { autoZooms, createProject, trackingWarnings, validateProject } from './Core/timeline.mjs';

const base = dirname(fileURLToPath(import.meta.url));
const configPort = Number(process.env.STILLFRAME_PORT || 7462);
const token = process.env.STILLFRAME_TOKEN;
if (!token || !/^[a-f0-9]{64}$/i.test(token) || !Number.isInteger(configPort) || configPort < 1 || configPort > 65535) {
  console.error('Set STILLFRAME_TOKEN to 64 hex digits and STILLFRAME_PORT to a valid port.');
  process.exit(2);
}
const data = resolve(process.env.STILLFRAME_DATA || join(homedir(), 'Movies', 'Stillframe'));
const helper = process.env.STILLFRAME_CAPTURE || join(base, 'build', 'stillframe-capture');
const renderer = process.env.STILLFRAME_RENDERER || join(base, 'Render', 'render.py');
const auth = Buffer.from(token);
delete process.env.STILLFRAME_TOKEN;
const host = '127.0.0.1:' + configPort;
const origin = 'http://' + host;
const idPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const regionPattern = /^(?:display|window)$/;
const fileNames = Object.freeze({screen:'screen.mov', camera:'camera.mov', mic:'mic.m4a', events:'events.json'});
const projectDir = id => join(data, id);
const media = (kind, id, rev) => origin + '/media/' + kind + '/' + id + (kind === 'source' ? '.mov' : '.mp4') + '?token=' + token + (rev ? '&rev=' + rev : '');
const jobs = new Set(), jobGroups = new WeakSet();
function signalJob(p,signal='SIGTERM') {
  try {
    if (p.pid && jobGroups.has(p)) process.kill(-p.pid,signal);
    else p.kill(signal);
  } catch (e) { if (e.code !== 'ESRCH') console.error('Could not signal child: '+e.message); }
}
let active = null, project = null, projectId = null, phase = 'idle', error = null, warning = null;
let exportJob = {state:'idle'}, previewJob = {state:'idle'};
let retainedPreview = null, previewFilePin = null;
const exportKey = () => randomBytes(16).toString('hex');
const validExportKey = value => typeof value === 'string' && /^[a-f0-9]{32}$/.test(value);
let exportSlot = exportKey(), motionEpoch = exportKey();
const previewWaiters = new Set(), mediaResponses = new Set();
// Keep the existing UI heartbeat and progress updates. A preview status
// response may wake earlier once its validated result is published.
const PREVIEW_WAIT_MS = 600;
const MAX_PREVIEW_WAITERS = 4;
function waitForPreview(res) {
  if (previewJob.state !== 'running' || res.destroyed || previewWaiters.size >= MAX_PREVIEW_WAITERS) return;
  return new Promise(resolve => {
    const done = () => {
      clearTimeout(timer);
      previewWaiters.delete(done);
      res.off('close',done);
      resolve();
    };
    const timer = setTimeout(done,PREVIEW_WAIT_MS);
    previewWaiters.add(done);
    res.once('close',done);
  });
}
function setPreviewJob(next) {
  previewJob = next;
  if (next.state !== 'running') {
    retainedPreview = null;
    for (const done of previewWaiters) done();
  }
}
const whisperModel = process.env.STILLFRAME_WHISPER_MODEL;
let transcription = {available:!!whisperModel,state:'idle'};
let tracking = {state:'idle'};
let locked = false, exiting = false, projectRevision = 0, previewRevision = 0;

class Problem extends Error {
  constructor(status, error) { super(error); this.status = status; }
}
const bad = error => { throw new Problem(400, error); };
const conflict = error => { throw new Problem(409, error); };

const motion=createSourceMotion({data,python:process.env.STILLFRAME_PYTHON || 'python3',
  script:join(base,'scripts','check-capture-motion.py'),
  context:()=>({ready:!exiting && !active && !locked && phase==='editing' &&
    previewJob.state!=='running' && exportJob.state!=='running',id:projectId,epoch:motionEpoch,duration:project?.duration}),
  register:child=>{jobs.add(child);jobGroups.add(child);},
  unregister:child=>jobs.delete(child), signal:signalJob});
function isAuthorized(value) {
  return typeof value === 'string' && value.length === auth.length &&
    Buffer.byteLength(value) === auth.length && timingSafeEqual(Buffer.from(value), auth);
}
function status() {
  return {phase, project, projectId, error, warning, export:exportJob, exportSlot, motionEpoch, preview:previewJob, waitPreview:true, previewTitleStable:true, previewProfiles:true,
    transcription, transcriptionReceipts:true, tracking, sourceUrl:projectId && project ? media('source', projectId) : null};
}
async function exists(path) {
  try { return (await stat(path)).isFile(); } catch (e) { if (e.code !== 'ENOENT') throw e; return false; }
}
async function atomic(path, value) {
  const tmp = path + '.' + randomBytes(8).toString('hex') + '.tmp';
  try {
    await writeFile(tmp, JSON.stringify(value, null, 2) + '\n', {flag:'wx',mode:0o600});
    await rename(tmp, path);
  } catch (e) {
    if (e.code==='ENOSPC' || e.code==='EDQUOT') {
      throw new Problem(507,'Not enough storage to save. Free some space and try again.');
    }
    throw e;
  } finally {
    await rm(tmp, {force:true});
  }
}
function retirePreview() {
  const rev=previewJob.rev || retainedPreview?.rev, id=projectId;
  retainedPreview=null; previewFilePin=null;
  if (rev && id) void rm(join(projectDir(id),'preview-'+rev+'.mp4'),{force:true}).catch(()=>{});
  if (previewJob.state !== 'running') previewJob={state:'idle'};
}
function switchProject(next,id) {
  motion.reset(); motionEpoch=exportKey();
  retirePreview();
  project=next; projectId=id; exportSlot=exportKey(); projectRevision++; previewRevision++; tracking={state:'idle'};
}
async function persistEdits(candidate,{directSave=false}={}) {
  if (!isDeepStrictEqual(candidate,project)) {
    // Title selects neither captured assets nor rendered text. Every other
    // field, including an unknown future field, still invalidates the draft.
    const {title:_previousTitle,...previousContent}=project;
    const {title:_nextTitle,...nextContent}=candidate;
    const changesPreview=!isDeepStrictEqual(previousContent,nextContent);
    const file=join(projectDir(projectId),'project.json');
    try { await atomic(file,candidate); }
    catch (e) {
      // Only direct saves offer a Save retry. Preserve typed storage errors
      // and leave other callers of this shared write on their existing path.
      if (!directSave || e instanceof Problem) throw e;
      if (e?.code==='EISDIR' && e.syscall==='rename' && e.dest===file)
        throw new Problem(500,'A folder named project.json blocks this save. Keep Stillframe open, move that folder out of this project, then click Save again.');
      throw new Problem(500,"Stillframe couldn't save these changes. Keep Stillframe open, check access to the project folder, then click Save again.");
    }
    if (changesPreview) {
      retirePreview();
      previewRevision++;
    }
    project=candidate;
    exportSlot=exportKey(); projectRevision++;
  }
}
async function captureList() {
  return new Promise((done, fail) => {
    const p = spawn(helper, ['list'], {stdio:['ignore','pipe','pipe']});
    jobs.add(p);
    const timer = setTimeout(() => p.kill(), 20000); timer.unref();
    let out = '', err = '';
    p.stdout.on('data', b => {out += b; if (out.length > 1_000_000) p.kill();});
    p.stderr.on('data', b => {err = (err + b).slice(-3000);});
    p.on('error', e => fail(new Problem(503, 'Capture helper unavailable: ' + e.message)));
    p.on('close', code => {
      clearTimeout(timer); jobs.delete(p);
      if (code !== 0) return fail(new Problem(503, err.trim() || 'Capture helper could not list sources. Check macOS Screen Recording permission.'));
      try {
        const value = JSON.parse(out);
        if (!Array.isArray(value.displays) || !Array.isArray(value.windows)) throw Error();
        done({displays:value.displays,windows:value.windows,microphones:value.microphones || [],cameras:value.cameras || []});
      } catch { fail(new Problem(502, 'Invalid response from capture helper.')); }
    });
  });
}
function captureArgs(body, dir) {
  const mode = ['display','window'].filter(key => body[key] !== undefined && body[key] !== null && body[key] !== '');
  if (mode.length !== 1 || !regionPattern.test(mode[0]) || !/^\d{1,10}$/.test(String(body[mode[0]]))) bad('Select exactly one display or window.');
  const args = ['record','--output',dir,'--' + mode[0],String(body[mode[0]])];
  if (body.region !== undefined && body.region !== null) {
    const region = body.region;
    if (mode[0] !== 'display' || !Array.isArray(region) || region.length !== 4 ||
        region.some(x => typeof x !== 'number' || !Number.isFinite(x) || Math.abs(x) > 32768) ||
        region[0] < 0 || region[1] < 0 || region[2] < 2 || region[3] < 2) bad('Invalid display-relative region.');
    args.push('--region', region.join(','));
  }
  for (const key of ['mic','camera']) {
    if (body[key] === undefined || body[key] === null || body[key] === '' || body[key] === false) continue;
    if (typeof body[key] !== 'string' || body[key].length > 256 || /[\x00-\x1f]/.test(body[key])) bad('Invalid ' + key + ' device.');
    args.push('--' + key,body[key]);
  }
  if (body.systemAudio === true || body.system_audio === true) args.push('--system-audio');
  if (body.fps !== undefined && body.fps !== null) {
    if (![30,60].includes(body.fps)) bad('Capture FPS must be 30 or 60.');
    args.push('--fps',String(body.fps));
  }
  return args;
}
function sourceSize(metadata) {
  return [metadata.width,metadata.height].every(n=>Number.isInteger(n) && n>0 && n<=32768) ?
    {width:metadata.width,height:metadata.height} : undefined;
}
function constrainAssets(value, original = null) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) bad('Expected a project object.');
  for (const [key, name] of Object.entries(fileNames)) {
    if (value[key] != null && value[key] !== name) bad('Invalid project asset: ' + key);
    if (original && (value[key] ?? null) !== (original[key] ?? null)) bad('Recorded assets cannot be changed in the editor.');
  }
  if (value.screen !== 'screen.mov') bad('Project has no screen recording.');
  if (original && !isDeepStrictEqual(value.sourceSize,original.sourceSize)) bad('Recorded source dimensions are immutable.');
  try { return validateProject(value); } catch (e) { bad(e.message); }
}
async function finishCapture(run, code) {
  clearTimeout(run.timer); jobs.delete(run.child);
  if (active !== run) return;
  try {
    if (code !== 0 || run.failure) throw Error(run.failure || run.stderr.trim() || 'Capture stopped before completing.');
    if (!(await exists(join(run.dir,fileNames.screen)))) throw Error('Missing screen recording.');
    const ev = JSON.parse(await readFile(join(run.dir,fileNames.events),'utf8'));
    const p = createProject(ev,{sourceSize:sourceSize(ev)});
    p.screen = fileNames.screen; p.events = fileNames.events;
    for (const key of ['camera','mic']) if (await exists(join(run.dir,fileNames[key]))) p[key] = fileNames[key];
    const validated = constrainAssets(p);
    try {
      await atomic(join(run.dir,'project.json'), validated);
    } catch (e) {
      // Only this write happens after a successful helper and verified project inputs.
      // status() still refers to the previous project until switchProject below.
      if (!(e instanceof Problem) || e.status !== 507) throw e;
      throw new Problem(507, 'Not enough storage to create an editing project. ' +
        'Original files were left in local capture folder ' + run.id + '.');
    }
    switchProject(validated,run.id);
    previewJob = {state:'idle'}; exportJob = {state:'idle'}; transcription={available:!!whisperModel,state:'idle'};
    phase = 'editing'; error = null; warning = run.warning || null;
  } catch (e) {
    phase = 'error'; error = e.message;
    // Keep partial captures, if the helper created any, for manual recovery.
  } finally { active = null; }
}
async function startCapture(body) {
  if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' || transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
  const id = randomUUID(), dir = projectDir(id), args = captureArgs(body, dir);
  motion.reset();
  locked = true;
  try {
    await mkdir(dir,{mode:0o700});
    const child = spawn(helper,args,{stdio:['pipe','pipe','pipe']});
    const run = {child,id,dir,stderr:'',failure:null,warning:null,timer:null};
    active = run; jobs.add(child); phase = 'starting'; error = null; warning = null;
    let linebuf = '';
    child.stdin.on('error', () => {});
    child.stderr.on('data', b => {run.stderr = (run.stderr + b).slice(-4000);});
    child.stdout.on('data', b => {
      linebuf += b;
      for (let i; (i = linebuf.indexOf('\n')) >= 0;) {
        const line = linebuf.slice(0,i); linebuf = linebuf.slice(i+1);
        try {
          const msg = JSON.parse(line);
          if (msg.status === 'recording' && phase === 'starting') {
            clearTimeout(run.timer); phase = 'recording';
          }
          if (msg.status === 'warning') run.warning = [run.warning,String(msg.message || 'An optional recording track was unavailable.')].filter(Boolean).join(' ');
          if (msg.status === 'error') run.failure = String(msg.message || 'Capture helper error');
        } catch {}
      }
      if (linebuf.length > 10000) linebuf = '';
    });
    child.on('error', e => {run.failure = e.message;});
    child.on('close', code => {void finishCapture(run,code);});
    run.timer = setTimeout(() => {
      run.failure = 'Capture did not become ready. Check macOS recording permissions.';
      child.stdin.end('STOP\n');
      const kill = setTimeout(() => child.kill(),5000); kill.unref();
    },45000); run.timer.unref();
  } finally { locked = false; }
  return status();
}
function stopCapture() {
  if (!active) conflict('There is no recording to stop.');
  if (phase === 'stopping') return status();
  phase = 'stopping';
  clearTimeout(active.timer);
  const {child} = active;
  child.stdin.end('STOP\n');
  active.timer = setTimeout(() => child.kill(),45000); active.timer.unref();
  return status();
}
async function openDemo() {
  if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' || transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
  locked=true;
  const id=randomUUID(), dir=projectDir(id);
  try {
    await mkdir(dir,{mode:0o700});
    const demo=join(base,'Demo');
    await Promise.all(['screen.mov','events.json','camera.mov'].map(name=>copyFile(join(demo,name),join(dir,name))));
    const ev=JSON.parse(await readFile(join(dir,'events.json'),'utf8'));
    const candidate=constrainAssets(createProject(ev,{title:'Fieldnotes • synthetic demo',camera:'camera.mov',sourceSize:sourceSize(ev)}));
    await atomic(join(dir,'project.json'),candidate);
    switchProject(candidate,id); phase='editing'; error=null; warning=null;
    previewJob={state:'idle'}; exportJob={state:'idle'}; transcription={available:!!whisperModel,state:'idle'};
  } catch(e) {
    await rm(dir,{recursive:true,force:true});
    throw e;
  } finally {locked=false;}
  return status();
}

async function loadProject(id) {
  if (!idPattern.test(id || '')) bad('Invalid project ID.');
  let raw;
  try { raw = await readFile(join(projectDir(id),'project.json'),'utf8'); }
  catch (e) { if (e.code === 'ENOENT') throw new Problem(404,'Project not found.'); throw e; }
  return constrainAssets(JSON.parse(raw));
}
async function listProjects() {
  const entries=(await readdir(data,{withFileTypes:true})).filter(ent => ent.isDirectory() && idPattern.test(ent.name));
  // Keep validation and stat in order for each manifest. Store by directory
  // position so equal mtimes retain their original order, not completion order.
  const items=new Array(entries.length);
  let next=0;
  async function scan() {
    while (next < entries.length) {
      const i=next++, id=entries[i].name;
      try {
        const {duration,title}=await loadProject(id);
        const {mtime}=await stat(join(projectDir(id),'project.json'));
        items[i]={id,updatedAt:mtime.toISOString(),duration,title:typeof title==='string' ? title : undefined};
      } catch {}
    }
  }
  if (entries.length <= 1) await scan();
  else await Promise.all([scan(),scan()]);
  return {projects:items.filter(Boolean).sort((a,b) => b.updatedAt.localeCompare(a.updatedAt))};
}
async function draftInputs(dir,p) {
  // Only fixed asset names from constrainAssets, no contents or paths in receipts.
  try {
    const pins=await Promise.all(Object.entries(fileNames).filter(([key])=>p[key]).map(async ([key,name])=>{
      let v;
      try { v=await lstat(join(dir,name),{bigint:true}); }
      catch (error) {
        // Recheck explicit muted absence like any other Draft source pin.
        if (key==='mic' && name==='mic.m4a' && p.style?.micVolume===0 && error?.code==='ENOENT')
          return [key,null];
        throw error;
      }
      if(!v.isFile()) throw Error('Draft input changed');
      return [key,v.dev,v.ino,v.size,v.mtimeNs,v.ctimeNs];
    }));
    return pins.length ? pins : null;
  } catch { return null; }
}
async function renderMedia(body, preview) {
  if (!project || !projectId) conflict('Open or record a project first.');
  if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' || transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
  const hasReceipt = !preview && ['requestId','exportSlot','projectId'].some(key => body[key] !== undefined);
  if (hasReceipt) {
    if (!validExportKey(body.requestId) || !validExportKey(body.exportSlot) ||
        typeof body.projectId !== 'string' || !idPattern.test(body.projectId)) bad('Invalid export request identity.');
    if (body.projectId !== projectId) conflict('Project changed before export. Check the open project.');
    if (body.exportSlot !== exportSlot) conflict('The export slot has changed. Check the project output before retrying.');
  }
  const profile = preview ? body.profile : undefined;
  if (profile !== undefined) {
    if (!['draft30','motion60'].includes(profile) || !validExportKey(body.requestId) ||
        typeof body.projectId!=='string' || !idPattern.test(body.projectId) ||
        ['width','height','fps','quality','codec','kind'].some(key=>body[key]!==undefined))
      bad('Choose a supported Draft profile.');
    if (body.projectId!==projectId) conflict('Project changed before rendering. Check the open project.');
  }
  const kind = preview ? 'mp4' : body.kind;
  if (!['mp4','gif'].includes(kind)) bad('Choose mp4 or gif.');
  const quality = preview ? 'draft' : body.quality ?? 'balanced';
  const codec = preview ? 'h264' : body.codec ?? 'h264';
  if (!['draft','balanced','high'].includes(quality)) bad('Choose draft, balanced or high quality.');
  if (!['h264','hevc'].includes(codec)) bad('Choose H.264 or HEVC.');
  if (kind === 'gif' && (body.codec !== undefined || body.quality !== undefined)) {
    bad('MP4 quality and codec settings do not apply to GIF.');
  }
  for (const key of ['width','height','fps']) {
    if (body[key] !== undefined && (!Number.isInteger(body[key]) || body[key] < (key === 'fps' ? 1 : 64) ||
       body[key] > (key === 'fps' ? 60 : 4096) || (key !== 'fps' && body[key] % 2))) bad('Invalid ' + key);
  }
  const id = projectId, dir = projectDir(id), rev = randomBytes(8).toString('hex'), revision=previewRevision;
  const snapshot = join(dir,'.render-' + rev + '.json');
  const output = join(dir,preview ? 'preview-' + rev + '.mp4' : 'Stillframe-' + new Date().toISOString().replace(/[:.]/g,'-') + '-' + rev.slice(0,5) + '.' + kind);
  const setJob = x => {
    if (preview) setPreviewJob({...x, ...(profile ? {profile,attempt:body.requestId} : {})});
    else exportJob = {...x, ...(hasReceipt ? {requestId:body.requestId,requestSlot:body.exportSlot} : {})};
  };
  motion.interrupt();
  locked = true;
  if (!preview) {
    // Claim the slot before the first await: a status check can overtake a
    // lost HTTP reply while the project snapshot is still being written.
    exportSlot = exportKey();
    if (hasReceipt) setJob({state:'running',progress:0});
  }
  try {
    await atomic(snapshot,project);
    // Quit may run while the snapshot write is waiting on disk. Do not start
    // an encoder after the shutdown handler has signalled the known children.
    if (exiting) throw new Problem(503,'Stillframe is shutting down.');
    const args = [renderer,'--project',snapshot,'--output',output,'--progress'];
    if (kind === 'mp4') args.push('--quality',quality,'--codec',codec);
    if (preview) args.push('--preview-job');
    for (const key of ['width','height','fps']) if (body[key] !== undefined) args.push('--' + key,String(body[key]));
    if (preview && body.fps === undefined) args.push('--fps',profile==='motion60'?'60':'30');
    if (preview && body.width === undefined && body.height === undefined) {
      if (['source','original','auto'].includes(project.style?.aspect)) {
        // Preserve the source aspect and the 960-pixel Draft budget. If
        // recorded dimensions are unavailable or very thin, use renderer sizing.
        let size = project.sourceSize;
        if (size && Number.isFinite(size.width) && Number.isFinite(size.height) &&
            size.width>0 && size.height>0 &&
            Math.max(size.width/size.height,size.height/size.width)<=15) {
          args.push(size.width >= size.height ? '--width' : '--height','960');
        }
      } else {
        const dims = {'9:16':[540,960],'1:1':[640,640],'4:3':[800,600],'4:5':[576,720],'16:10':[960,600]};
        const [w,h] = dims[project.style?.aspect] || [960,540];
        args.push('--width',String(w),'--height',String(h));
      }
    }
    const prior = previewJob, draftProject=project;
    const pinned = preview ? await draftInputs(dir,draftProject) : null;
    if (exiting) throw new Problem(503,'Stillframe is shutting down.');
    if (profile && !pinned) {
      retirePreview();
      throw new Problem(409,'Could not verify the recording for this Draft.');
    }
    // Only a profile switch retains one current, authorized file during the new render.
    const retain = !!profile && prior.state==='done' && !!prior.rev &&
      (prior.profile || 'draft30')!==profile && pinned && isDeepStrictEqual(previewFilePin,pinned);
    if (retain) retainedPreview={projectId:id,revision,rev:prior.rev,pinned,draftProject};
    const startedAt=Date.now();
    const p = spawn(process.env.STILLFRAME_PYTHON || 'python3',args,{detached:true,stdio:['ignore','pipe','pipe']});
    jobs.add(p); jobGroups.add(p);
    if (!hasReceipt) setJob({state:'running',progress:0});
    let stderr = '', cause = '', outputLog = '', progress = 0;
    p.stdout.on('data',b => {
      outputLog += b;
      for(let i;(i=outputLog.indexOf('\n'))>=0;) {
        const line=outputLog.slice(0,i); outputLog=outputLog.slice(i+1);
        try {
          const {progress:fraction}=JSON.parse(line);
          if (typeof fraction==='number' && Number.isFinite(fraction) && fraction>=progress && fraction<=1) {
            progress=fraction; setJob({state:'running',progress});
          }
        } catch {}
      }
      if (outputLog.length>10000) outputLog='';
    });
    p.stderr.on('data',b => {stderr = (stderr + b).slice(-4000);});
    p.on('error',e => {cause = e.message;});
    p.on('close',async code => {
      jobs.delete(p);
      try {
        // Starting the new job already retires the old draft URL. Remove just
        // that exact generated file even if the new encoder fails. A
        // shutdown interrupt still preserves the last completed draft.
        if (preview && prior.rev && !retain && (!exiting || code===0)) {
          await rm(join(dir,'preview-' + prior.rev + '.mp4'),{force:true}).catch(()=>{});
        }
        if (code !== 0 || !(await exists(output))) throw Error(cause || stderr.trim() || (preview ? 'Preview failed.' : 'Export failed.'));
        const sameInputs = preview && pinned && isDeepStrictEqual(pinned,await draftInputs(dir,draftProject));
        if (profile && !sameInputs) throw new Problem(409,'The recording changed while rendering this Draft.');
        if (retain && !exiting) await rm(join(dir,'preview-' + prior.rev + '.mp4'),{force:true}).catch(()=>{});
        if (preview && previewRevision !== revision) {
          await rm(output,{force:true});
          setJob({state:'idle'});
          return;
        }
        if (preview) previewFilePin=sameInputs?pinned:null;
        const elapsedMs=Date.now()-startedAt;
        setJob(preview ? {state:'done',url:media('preview',id,rev),rev,elapsedMs} :
          {state:'done',path:output,elapsedMs,kind,...(kind==='mp4'?{codec,quality}:{})});
      } catch (e) {
        await rm(output,{force:true}).catch(() => {});
        const stillCurrent=retain && !exiting && isDeepStrictEqual(pinned,await draftInputs(dir,draftProject)) &&
          previewRevision===revision;
        if (retain && !stillCurrent && !exiting) await rm(join(dir,'preview-' + prior.rev + '.mp4'),{force:true}).catch(()=>{});
        if (!stillCurrent && preview) previewFilePin=null;
        if (stillCurrent) {
          setPreviewJob({...prior, switchFailure:{profile, attempt:body.requestId}});
        } else setJob(preview && previewRevision !== revision ? {state:'idle'} :
          {state:'error', message:profile ? 'Could not render the selected Draft. Try again.' : e.message});
      } finally { await rm(snapshot,{force:true}).catch(() => {}); }
    });
  } catch (e) {
    await rm(snapshot,{force:true});
    if (hasReceipt) setJob({state:'error',message:e.message});
    throw e;
  } finally { locked = false; }
  return status();
}
function runLocal(cmd,args,timeout=0) {
  return new Promise((resolveRun,reject) => {
    if (exiting) return reject(Error('Stillframe is shutting down.'));
    const p=spawn(cmd,args,{detached:!!timeout,stdio:['ignore','ignore','pipe']});
    jobs.add(p);
    if (timeout) jobGroups.add(p);
    let stderr='', cause='', timer=null, killTimer=null;
    if (timeout) {
      timer=setTimeout(()=>{
        cause='Tracking timed out. Try a shorter mask interval.';
        signalJob(p);
        killTimer=setTimeout(()=>signalJob(p,'SIGKILL'),2500);
        killTimer.unref();
      },timeout);
      timer.unref();
    }
    p.stderr.on('data',b=>{stderr=(stderr+b).slice(-3500);});
    p.on('error',e=>{cause=e.message;});
    p.on('close',code=>{
      jobs.delete(p);
      if(timer) clearTimeout(timer);
      if(killTimer) clearTimeout(killTimer);
      if(code===0 && !cause)resolveRun();
      else reject(Error(cause || stderr.trim() || cmd+' failed.'));
    });
  });
}

async function transcribe(body) {
  if (!project?.mic || !projectId) conflict('Record microphone audio before generating captions.');
  const hasReceipt = ['requestId','exportSlot','projectId'].some(key => body[key] !== undefined);
  if (hasReceipt && (!validExportKey(body.requestId) || !validExportKey(body.exportSlot) ||
      typeof body.projectId !== 'string' || !idPattern.test(body.projectId))) bad('Invalid transcription request identity.');
  if (!whisperModel || !(await exists(resolve(whisperModel)))) throw new Problem(503,'Configure a local Whisper model with STILLFRAME_WHISPER_MODEL.');
  if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' || transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
  // Validate against the live project after the model stat. Reopening even
  // the same project advances this slot and rejects a delayed submission.
  if (hasReceipt && (body.projectId !== projectId || body.exportSlot !== exportSlot)) conflict('The project changed before transcription. Check the open project.');
  if (!project?.mic || !projectId) conflict('Record microphone audio before generating captions.');
  if (project.captions?.length && body.replace !== true) conflict('This project already has captions. Remove them or explicitly replace them.');
  const language = body.language || 'auto';
  if (typeof language !== 'string' || !/^(?:auto|[a-z]{2,3})$/.test(language)) bad('Invalid speech language.');
  const dir = projectDir(projectId);
  const tag=join(dir,'.transcription-'+randomBytes(8).toString('hex'));
  const identity=hasReceipt ? {requestId:body.requestId,requestSlot:body.exportSlot} : {};
  const setJob=next => { transcription={available:true,...next,...identity}; };
  if (hasReceipt) exportSlot=exportKey();
  setJob({state:'running'});
  void (async () => {
    try {
      await runLocal(process.env.STILLFRAME_FFMPEG || 'ffmpeg',['-v','error','-nostdin','-i',join(dir,fileNames.mic),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',tag+'.wav']);
      await runLocal(process.env.STILLFRAME_WHISPER || 'whisper-cli',['-m',resolve(whisperModel),'-f',tag+'.wav','-l',language,'-osrt','-of',tag]);
      const captions=parseSrt(await readFile(tag+'.srt','utf8'),project.duration);
      if (!captions.length) throw Error('No speech captions were generated.');
      const candidate=constrainAssets({...project,captions},project);
      await persistEdits(candidate);
      setJob({state:'done'});
    } catch (e) { setJob({state:'error',message:e.message}); }
    finally { await Promise.all([tag+'.wav',tag+'.srt'].map(p=>rm(p,{force:true}).catch(()=>{}))); }
  })();
  return status();
}

async function trackMask(body) {
  if (!project || !projectId || (body.projectId && body.projectId !== projectId)) conflict('Open the current project before tracking a mask.');
  if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' ||
      transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
  const {index} = body;
  if (!Number.isInteger(index) || index < 0 || index >= (project.masks?.length || 0)) bad('Select a saved mask to track.');
  const mask=project.masks[index], anchor=body.anchor ?? mask.start;
  if (mask.end-mask.start>99) bad('Track up to 99 seconds at a time. Split longer sections.');
  if (!Number.isFinite(anchor) || anchor<mask.start || anchor>=mask.end) bad('Set a reference inside the selected mask interval.');
  const id=projectId, rev=projectRevision, dir=projectDir(id);
  const tag=join(dir,'.tracking-'+randomBytes(8).toString('hex'));
  const maskPath=tag+'-seed.json', resultPath=tag+'-motion.json';
  const native=process.env.STILLFRAME_NATIVE_TRACKER;
  const swift=process.env.STILLFRAME_SWIFT_TRACKER;
  const portable=process.env.STILLFRAME_TRACKER;
  if (process.platform==='darwin' && !native && !swift && !portable)
    throw new Problem(503,'The Swift tracking helper is missing. Rebuild the Stillframe preview.');
  const backend=portable ? 'opencv' : native ? 'vision' : swift ? 'swift' : 'opencv';
  tracking={state:'running',index,backend};
  void (async()=>{
    try {
      const {start,end,x,y,width,height}=mask;
      await atomic(maskPath,{start,end,x,y,width,height,anchor});
      const args=['--source',join(dir,fileNames.screen),'--mask',maskPath,'--output',resultPath];
      if (backend==='vision' || backend==='swift') await runLocal(backend==='vision' ? native : swift,args,240000);
      else await runLocal(process.env.STILLFRAME_PYTHON || 'python3',
        ['-B',portable || join(base,'Render','track_mask.py'),...args],240000);
      if (projectId!==id || projectRevision!==rev) throw Error('The project changed before tracking finished.');
      if ((await stat(resultPath)).size > 2_000_000) throw Error('Tracking data exceeded the project limit.');
      const data=JSON.parse(await readFile(resultPath,'utf8'));
      if (!Array.isArray(data?.keyframes) || !Array.isArray(data?.lost)) throw Error('Tracker returned incomplete motion data.');
      const masks=project.masks.slice();
      masks[index]={...mask,tracking:{
        keyframes:data.keyframes.map(({t,x,y})=>({t,x,y})),
        lost:data.lost.map(({start,end})=>({start,end})),
      }};
      await persistEdits(constrainAssets({...project,masks},project));
      const lostCount=trackingWarnings(project,true).filter(g=>g.index===index).length;
      tracking={state:'done',index,backend,lostCount,
        message:lostCount ? 'Tracking lost the target in '+lostCount+' interval(s) in the edit. Review the rendered preview.' :
          'Tracking finished. Review the rendered preview before exporting.'};
    } catch(e) {
      const message=(e.message || 'Tracking failed.').split('\n').filter(Boolean).slice(-2).join(' ');
      tracking={state:'error',index,backend,message:message+' No new track was applied.'};
    } finally { await Promise.all([maskPath,resultPath].map(p=>rm(p,{force:true}).catch(()=>{}))); }
  })();
  return status();
}

async function body(req) {
  if (!/^application\/json(?:;|$)/i.test(req.headers['content-type'] || '')) throw new Problem(415,'Send application/json.');
  const chunks = []; let bytes = 0;
  for await (const b of req) {
    bytes += b.length;
    if (bytes > 8_000_000) throw new Problem(413,'Request too large.');
    chunks.push(b);
  }
  let obj;
  try { obj = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch { bad('Invalid JSON.'); }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) bad('Expected JSON object.');
  return obj;
}
function send(res, code, value) {
  const s = JSON.stringify(value);
  res.writeHead(code,{'content-type':'application/json; charset=utf-8','content-length':Buffer.byteLength(s),'cache-control':'no-store','x-content-type-options':'nosniff'});
  res.end(s);
}
async function serveMedia(req,res,url) {
  if (!isAuthorized(url.searchParams.get('token'))) throw new Problem(403,'Unauthorized.');
  const match = /^\/media\/(preview|source)\/([a-f\d-]+)\.(?:mp4|mov)$/i.exec(url.pathname);
  if (!match || !idPattern.test(match[2]) || match[2] !== projectId) throw new Problem(404,'Media not found.');
  const [,kind,id] = match;
  const rev = url.searchParams.get('rev');
  const held=retainedPreview;
  const servingHeld = kind==='preview' && previewJob.state==='running' &&
    held?.projectId===id && held.revision===previewRevision && held.rev===rev &&
    isDeepStrictEqual(held.pinned,await draftInputs(projectDir(id),held.draftProject)) &&
    retainedPreview===held && projectId===id && previewJob.state==='running';
  if (kind === 'preview' && (!rev || !/^[a-f0-9]{16}$/.test(rev) || (previewJob.rev !== rev && !servingHeld)))
    throw new Problem(404,'Preview not found.');
  const path = join(projectDir(id),kind === 'source' ? 'screen.mov' : 'preview-' + rev + '.mp4');
  if (!(await exists(path))) throw new Problem(404,'Media not found.');
  const {size} = await stat(path);
  if (exiting || res.destroyed) return res.destroy();
  let start = 0, end = size - 1, partial = false;
  const headers = {'accept-ranges':'bytes','content-type':kind === 'source' ? 'video/quicktime' : 'video/mp4','cache-control':'private, no-store','x-content-type-options':'nosniff','cross-origin-resource-policy':'same-origin'};
  if (req.headers.range) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range);
    if (m && m[1]) {start=Number(m[1]);end=m[2] ? Math.min(Number(m[2]),end) : end;}
    else if (m && m[2]) start=Math.max(0,size-Number(m[2]));
    if (!m || (!m[1] && !m[2]) || start > end || !Number.isSafeInteger(start) || !Number.isSafeInteger(end)) {
      res.writeHead(416,{'content-range':'bytes */'+size}); return res.end();
    }
    partial = true; headers['content-range'] = 'bytes ' + start + '-' + end + '/' + size;
  }
  headers['content-length'] = Math.max(0,end-start+1);
  res.writeHead(partial ? 206 : 200,headers);
  if (req.method === 'HEAD' || !size) return res.end();
  const stream = createReadStream(path,{start,end});
  mediaResponses.add(res);
  res.once('close',() => { mediaResponses.delete(res); stream.destroy(); });
  stream.on('error',() => res.destroy());
  stream.pipe(res);
}
await mkdir(data,{recursive:true,mode:0o700});
const server = createServer(async (req,res) => {
  try {
    if (req.headers.host !== host || (req.headers.origin && req.headers.origin !== origin) ||
        req.headers['sec-fetch-site'] === 'cross-site') throw new Problem(403,'Local access only.');
    if (exiting) throw new Problem(503,'Stillframe is shutting down.');
    if (!req.url?.startsWith('/') || req.url.startsWith('//')) throw new Problem(400,'Invalid URL.');
    const url = new URL(req.url,origin);
    const route = req.method + ' ' + url.pathname;
    if (['GET','HEAD'].includes(req.method) && url.pathname.startsWith('/media/')) return await serveMedia(req,res,url);
    if (!isAuthorized(req.headers['x-stillframe'])) throw new Problem(403,'Unauthorized.');
    let value;
    switch (route) {
      case 'GET /api/status':
        if (url.searchParams.get('wait') === 'preview') await waitForPreview(res);
        if (res.destroyed) return;
        if (exiting) throw new Problem(503,'Stillframe is shutting down.');
        value = status();
        break;
      case 'GET /api/sources': value = await captureList(); break;
      case 'GET /api/projects': value = await listProjects(); break;
      case 'GET /api/project': value = {project,projectId}; break;
      case 'POST /api/demo': await body(req); value=await openDemo(); break;
      case 'POST /api/start': value = await startCapture(await body(req)); break;
      case 'POST /api/stop': await body(req); value = stopCapture(); break;
      case 'POST /api/open': {
        const {id} = await body(req);
        if (active || locked || exportJob.state === 'running' || previewJob.state === 'running' || transcription.state === 'running' || tracking.state === 'running') conflict('Wait for the current operation to finish.');
        locked = true;
        try { switchProject(await loadProject(id),id); phase='editing'; error=null; warning=null; exportJob={state:'idle'}; previewJob={state:'idle'}; transcription={available:!!whisperModel,state:'idle'}; }
        finally { locked = false; }
        value=status(); break;
      }
      case 'POST /api/project-title': {
        const input=await body(req);
        if (!project || !projectId || active || locked || transcription.state === 'running' || tracking.state === 'running') conflict('No editable project is open.');
        if (input.projectId !== projectId) conflict('Project changed. Reload instead of overwriting.');
        if (typeof input.title !== 'string' || input.title.length > 80 ||
            Object.keys(input).some(key=>key!=='title' && key!=='projectId')) bad('Invalid project title.');
        locked=true;
        try {
          // Rename the current persisted contents, never overwrite them with
          // a client copy that may be older than the active draft.
          await persistEdits({...project,title:input.title},{directSave:true});
        } finally { locked=false; }
        value=status(); break;
      }
      case 'POST /api/project': {
        const input = await body(req);
        if (!project || !projectId || active || locked || transcription.state === 'running' || tracking.state === 'running') conflict('No editable project is open.');
        if (input.projectId && input.projectId !== projectId) conflict('Project changed. Reload instead of overwriting.');
        locked = true;
        try {
          const candidate = constrainAssets(input.project,project);
          if (candidate.duration !== project.duration) bad('Recorded source duration is immutable.');
          await persistEdits(candidate,{directSave:true});
        } finally { locked=false; }
        value=status(); break;
      }
      case 'POST /api/autozooms': {
        await body(req);
        if (!project || !projectId || active || locked || transcription.state === 'running' || tracking.state === 'running') conflict('No editable project is open.');
        locked = true;
        try {
          const eventPath = join(projectDir(projectId), fileNames.events);
          const events = JSON.parse(await readFile(eventPath,'utf8'));
          const candidate = constrainAssets({...project,zooms:autoZooms(events,{segments:project.segments})},project);
          await persistEdits(candidate);
        } finally { locked = false; }
        value=status(); break;
      }
      case 'POST /api/source-motion': value=await motion.check(await body(req),res); break;
      case 'POST /api/source-motion/cancel': value=motion.cancel(await body(req)); break;
      case 'POST /api/track-mask': value=await trackMask(await body(req)); break;
      case 'POST /api/transcribe': value=await transcribe(await body(req)); break;
      case 'POST /api/captions/import': {
        const {srt}=await body(req);
        if (!project || !projectId || active || locked || transcription.state === 'running' || tracking.state === 'running') conflict('No editable project is open.');
        locked=true;
        try {
          let captions;
          try { captions=parseSrt(srt,project.duration); } catch(e) { bad(e.message); }
          if (!captions.length) bad('No captions within the recording duration.');
          const candidate=constrainAssets({...project,captions},project);
          await persistEdits(candidate);
        } finally {locked=false;}
        value=status(); break;
      }
      case 'POST /api/captions/export': {
        await body(req);
        if (!project || !projectId || active || locked || transcription.state === 'running' || tracking.state === 'running') conflict('No editable project is open.');
        let srt;
        try { srt=formatEditedSrt(project); }
        catch (e) {
          if (e instanceof SrtTimingConflict) conflict(e.message);
          throw e;
        }
        if (!srt) conflict('No captions on the edited timeline.');
        const path=join(projectDir(projectId),'Captions-'+new Date().toISOString().replace(/[:.]/g,'-')+'.srt');
        await writeFile(path,srt,{flag:'wx',mode:0o600});
        value={path}; break;
      }
      case 'POST /api/preview': value=await renderMedia(await body(req),true); break;
      case 'POST /api/export': value=await renderMedia(await body(req),false); break;
      default: throw new Problem(404,'Not found.');
    }
    if (!res.destroyed) send(res,200,value);
  } catch (e) { if (!res.destroyed && !res.headersSent) send(res,e.status || 500,{error:e.message}); else res.destroy(); }
});
server.on('error',e => { console.error(e.message); process.exitCode = 1; });
server.listen(configPort,'127.0.0.1',() => console.log('Stillframe bridge listening on ' + origin));
function shutdown() {
  if (exiting) return;
  exiting = true;
  motion.reset();
  for (const done of previewWaiters) done();
  server.close();
  // A player that stopped reading must not keep the app alive during quit.
  for (const res of mediaResponses) res.destroy();
  // Draft URLs are session-bound; there is no reuse after a normal quit.
  retirePreview();
  if (active) { try { stopCapture(); } catch {} }
  for (const p of jobs) if (p !== active?.child) signalJob(p);
  const timeout=setTimeout(() => {for(const p of jobs) signalJob(p,'SIGKILL'); process.exit(0);}, 10000); timeout.unref();
}
process.on('SIGINT',shutdown);
process.on('SIGTERM',shutdown);
