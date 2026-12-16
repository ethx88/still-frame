// Read only the active project's original screen timestamps. Motion jobs do
// not own recording, playback, Draft, export, or an editor revision.
import { spawn } from 'node:child_process';
import { lstat, realpath } from 'node:fs/promises';
import { join } from 'node:path';

const key = /^[a-f0-9]{32}$/;
const limit = 30_000_000;
const asSeconds = us => (us / 1_000_000).toFixed(6);
const timeoutMs = 8000;
const aborted = 'Motion check canceled.';

export class MotionError extends Error {
  constructor(status,error) { super(error); this.status=status; }
}
const fail = (status,error)=>{ throw new MotionError(status,error); };
async function inspectAsset(data, id) {
  try {
    const root=await realpath(data);
    const folder=join(root,id);
    if (await realpath(folder)!==folder) return null;
    const stat=await lstat(join(folder,'screen.mov'),{bigint:true});
    if (!stat.isFile()) return null;
    return {folder, identity:[stat.dev,stat.ino,stat.size,stat.mtimeNs,stat.ctimeNs].join(':')};
  } catch { return null; }
}
function safeSummary(data, fps, startUs, endUs) {
  const w=data?.measuredWindow;
  if (data?.basis!=='original_screen_video_packet_pts' || data.requestedFps!==fps || !w ||
      w.windowStartSeconds!==startUs/1e6 || w.windowEndSecondsExclusive!==endUs/1e6 ||
      !Number.isSafeInteger(w.samples) || w.samples<0 || w.samples>15000 ||
      w.intervals!==Math.max(0,w.samples-1) || !Number.isSafeInteger(w.longIntervals) ||
      w.longIntervals<0 || w.longIntervals>w.intervals) return null;
  if (w.intervals && (!Number.isFinite(w.meanIntervalMs) || w.meanIntervalMs<0 ||
      !Number.isFinite(w.worstIntervalMs) || w.worstIntervalMs<w.meanIntervalMs ||
      !Number.isFinite(w.worstStartsAtScreenSeconds) || w.worstStartsAtScreenSeconds<startUs/1e6 ||
      w.worstStartsAtScreenSeconds>=endUs/1e6)) return null;
  return { samples:w.samples, intervals:w.intervals, longIntervals:w.longIntervals,
    meanMs:w.intervals?w.meanIntervalMs:null,worstMs:w.intervals?w.worstIntervalMs:null,
    worstAt:w.intervals?w.worstStartsAtScreenSeconds:null };
}

export function createSourceMotion({data, python, script, context, register, unregister, signal}) {
  let active=null;
  const canceled=new Set();
  function same(input) {
    const s=context();
    return !!s?.id && input.projectId===s.id && input.epoch===s.epoch;
  }
  function validPin(input) {
    return input && key.test(typeof input.requestId==='string' ? input.requestId : '') &&
      typeof input.projectId==='string' && typeof input.epoch==='string' && key.test(input.epoch);
  }
  function stop(job, reason=aborted) {
    if (!job || job.reason) return;
    job.reason=reason;
    if (job.child) {
      signal(job.child,'SIGTERM');
      job.kill=setTimeout(()=>signal(job.child,'SIGKILL'),250);
      job.kill.unref();
    }
  }
  function reset() {
    stop(active);
    canceled.clear();
  }
  function cancel(input) {
    if (!validPin(input) || Object.keys(input).some(k=>!['projectId','epoch','requestId'].includes(k)))
      fail(400,'Invalid motion check request.');
    if (same(input)) {
      canceled.add(input.requestId);
      if (canceled.size>24) canceled.delete(canceled.values().next().value);
      if (active?.id===input.requestId && active.epoch===input.epoch) stop(active);
    }
    return {ok:true};
  }
  async function check(input,res) {
    if (!validPin(input) || Object.keys(input).some(k=>!['projectId','epoch','requestId','startUs','endUs','fps'].includes(k)) ||
        ![30,60].includes(input.fps) || !Number.isSafeInteger(input.startUs) || !Number.isSafeInteger(input.endUs) ||
        input.startUs<0 || input.endUs<=input.startUs || input.endUs-input.startUs>limit)
      fail(400,'Choose a Source range of up to 30 seconds and a target of 30 or 60 fps.');
    if (!same(input) || !context().ready) fail(409,'Open the current Source before checking motion.');
    if (input.endUs>Math.round(context().duration*1e6)) fail(400,'The range extends beyond the original recording.');
    if (canceled.has(input.requestId) || res.destroyed) fail(409,aborted);
    if (active) fail(409,'Another motion check is finishing. Try again.');
    const run=active={id:input.requestId,epoch:input.epoch,reason:null,child:null,kill:null};
    const close=()=>stop(run); res.once('close',close);
    try {
      const asset=await inspectAsset(data,input.projectId);
      if (run.reason || !same(input) || res.destroyed) fail(409,aborted);
      if (!asset) fail(404,'The original screen recording is missing or cannot be used.');
      const {fps,startUs,endUs}=input;
      const child=run.child=spawn(python,['-B',script,asset.folder,'--source-window','--fps',String(fps),
        '--start',asSeconds(startUs),'--end',asSeconds(endUs)],{detached:true,stdio:['ignore','pipe','ignore']});
      register(child);
      let output='', failed=false;
      const timer=setTimeout(()=>stop(run,'Motion check timed out. Try a short motion range closer to the start.'),timeoutMs);
      timer.unref();
      try {
        child.stdout.setEncoding('utf8');
        child.stdout.on('data',chunk=>{
          if (run.reason) return;
          if (output.length+chunk.length>8192) stop(run,'Motion timing could not be read.');
          else output+=chunk;
        });
        const code=await new Promise(resolve=>{
          child.on('error',()=>{failed=true;});
          child.once('close',resolve);
        });
        if (run.reason) fail(409,run.reason);
        if (!same(input) || res.destroyed) fail(409,aborted);
        if (failed || code!==0) fail(422,'Could not read motion timing for this original recording.');
        const after=await inspectAsset(data,input.projectId);
        if (run.reason || !same(input) || res.destroyed || after?.identity!==asset.identity) fail(409,'The original recording changed. Check the current Source again.');
        let parsed;
        try { parsed=JSON.parse(output); } catch {}
        const observed=safeSummary(parsed,fps,startUs,endUs);
        if (!observed) fail(422,'Could not read motion timing for this original recording.');
        return {requestId:input.requestId,...observed};
      } finally {
        clearTimeout(timer); clearTimeout(run.kill); unregister(child);
      }
    } finally {
      res.off('close',close);
      if (active===run) active=null;
    }
  }
  return {check,cancel,reset,interrupt:()=>stop(active)};
}
