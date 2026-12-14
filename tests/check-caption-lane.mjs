import assert from 'node:assert/strict';
import {captionLaneRuns as compact} from '../UI/caption-lane.mjs';
const w=1000, duration=2000;
const clips=Array.from({length:3000},(_,i)=>({start:i*.5,end:i*.5+(i%10===9?.18:.62),text:`cue ${i}`}));
clips.splice(100,0,{start:50,end:180,text:'wide cue'});
const runs=compact(clips,duration,w);
assert(runs.length<400);
assert(runs.some(r=>!r.cluster && clips[r.index].text==='wide cue'));
const listCover=(list,t)=>list.some(x=>x.start<=t&&t<x.end);
for(let i=0;i<clips.length;i++) {
  const c=clips[i];
  for(const t of [c.start-.002,c.start,c.end-.002,c.end]) assert.equal(listCover(runs,t),listCover(clips,t));
}
for(const run of runs) {
  assert.equal(run.start,clips[run.index].start);
  assert.equal(run.end,Math.max(...clips.slice(run.index,run.lastIndex+1).map(c=>c.end)));
}
assert.equal(compact(clips.slice(0,300),duration,w),null);
assert.equal(compact(clips.toReversed(),duration,w),null);
assert.equal(compact(clips.map((_,i)=>({start:i,end:i+.1})),duration,w),null);
console.log('CAPTION LANE COVERAGE QA COMPLETE',clips.length,runs.length);
