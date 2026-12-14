import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {canSplitAt, keepsMediaOutside} from '../UI/range-selection.mjs';

const splitBefore = (segments, t) => segments.some(s => t > s.start && t < s.end);
const outsideBefore = (segments, a, b) => segments.some(s => s.start < a || s.end > b);
for (const count of [0, 1, 16, 63, 64, 512, 2048]) {
  const segments = Array.from({length:count}, (_, i) => ({start: 1+i/2, end: 1+i/2+(i%2 ? .5 : .25), rate: i%2 ? 1 : 2}));
  const probes = [NaN, Infinity, -Infinity, -1, 0, ...segments.flatMap(s => [s.start-.0001,s.start,s.start+.0001,s.end-.0001,s.end,s.end+.0001])];
  for (const [i, t] of probes.entries()) {
    const end = probes[(i*31+1)%probes.length];
    assert.equal(canSplitAt(segments, t), splitBefore(segments,t), [count,t]);
    assert.equal(keepsMediaOutside(segments,t,end), outsideBefore(segments,t,end), [count,t,end]);
  }
  assert.equal(keepsMediaOutside(segments, 0, count+2),false);
  if (count !== 512) continue;
  const many = Array.from({length:125000}, (_,i) => probes[i%probes.length]);
  const sample = (split, outside) => {
    let result=0; const before=performance.now();
    for (let i=0; i<many.length; i++) {
      result+=Number(split(segments,many[i]));
      result+=Number(outside(segments,i%2 ? 0 : many[i],i%2 ? count+2 : many[(i+101)%many.length]));
    }
    return [performance.now()-before,result];
  };
  const old=()=>sample(splitBefore,outsideBefore), next=()=>sample(canSplitAt,keepsMediaOutside);
  old();next();
  const rows=[[],[]];
  for(let i=0;i<7;i++) {
    let a,b; if(i%2) {b=next();a=old();} else {a=old();b=next();}
    assert.equal(a[1],b[1]);rows[0].push(a[0]);rows[1].push(b[0]);
  }
  let reads=0;
  const observed=new Proxy(segments,{get(obj,k) {if (typeof k==='string' && /^\d+$/.test(k)) reads++; return obj[k];}});
  const check=(fn,limit)=>{reads=0;fn();assert.ok(reads<=limit,[reads,limit]);return reads;};
  console.log(JSON.stringify({segments:count,pairs:many.length,
    oldMedianMs:rows[0].sort((a,b)=>a-b)[3],newMedianMs:rows[1].sort((a,b)=>a-b)[3],
    splitBoundaryReads:check(()=>canSplitAt(observed,172.25),11),
    fullRangeReads:check(()=>keepsMediaOutside(observed,0,count+2),2)}));
}
console.log('CUT CONTROL LOOKUP QA COMPLETE');
