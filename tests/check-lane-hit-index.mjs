import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {buildCaptionPreview, buildClusterSelection, buildLaneHitIndex} from '../UI/caption-preview.mjs';

let seed=12949;
const random=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/2**32);
const before=(clips,t)=>clips.findIndex(c=>c.start<=t&&t<c.end);
for(const size of [0,1,31,63,64,96,512,3000]) {
  for(const style of ['empty-gaps','touching','overlaps','shuffled']) {
    const clips=Array.from({length:size},(_,i)=>{
      const a=Math.floor(i/(style==='overlaps'?2:1))*2;
      return {start:a,end:a+(style==='touching'?2:style==='empty-gaps'?1:4+i%9),text:`Cue ${i}`};
    });
    if(style==='shuffled'&&size>2) [clips[0],clips[size-1]]=[clips[size-1],clips[0]];
    const tmax=Math.max(1,size*2+20),hit=buildLaneHitIndex(clips),preview=buildCaptionPreview(clips);
    const times=[NaN,Infinity,-Infinity,-10,0,-0,tmax,...clips.flatMap(c=>[c.start-.0001,c.start,c.start+.0001,c.end-.0001,c.end,c.end+.0001])];
    for(let j=0;j<4000;j++) times.push(random()*tmax-1);
    for(const t of times) {
      const found=before(clips,t);
      assert.equal(hit(t),found,[size,style,t]);
      assert.equal(preview(t),clips[found]?.text??'', [size,style,t]);
    }
    if(size!==3000||style!=='overlaps') continue;
    const probes=Array.from({length:125000},(_,i)=>times[i%times.length]);
    const go = resolve=>{
      let sum=0;
      const start=performance.now();
      for(const t of probes) sum+=resolve(t);
      return [performance.now()-start,sum];
    };
    const slow=t=>before(clips,t);
    go(slow);go(hit);
    const timesOld=[],timesNew=[];
    for(let j=0;j<5;j++) {
      let a,b;
      if(j%2){b=go(hit);a=go(slow);}else{a=go(slow);b=go(hit);}
      assert.equal(a[1],b[1]); timesOld.push(a[0]);timesNew.push(b[0]);
    }
    const med=values=>values.sort((a,b)=>a-b)[2];
    console.log(JSON.stringify({clips:size,lookups:probes.length,medianBeforeMs:med(timesOld),medianAfterMs:med(timesNew)}));
  }
}
for(const runCount of [0,1,63,64,700]) {
  let count=0;
  const runs=Array.from({length:runCount},(_,i)=>{
    const index=count, size=i%3+1; count+=size;
    return {index,lastIndex:count-1,cluster:size>1};
  });
  for(const set of [runs, runs.slice().reverse(), runs.slice(1)]) {
    const current=buildClusterSelection(set,count);
    for(const i of [NaN,Infinity,-Infinity,...Array.from({length:count*2+7},(_,j)=>(j-4)/2)])
      assert.equal(current(i),set.some(r=>r.cluster&&r.index<=i&&i<=r.lastIndex),[runCount,i]);
  }
}
console.log('LANE HIT INDEX QA COMPLETE');
