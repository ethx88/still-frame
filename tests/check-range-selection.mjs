import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
import { buildRangeSelection } from '../UI/range-selection.mjs';

const old = (segments, a, b) => {
  const picked = segments.findIndex(s => s.start === a && s.end === b);
  const hasMedia = b > a && segments.some(s => s.end > a && s.start < b);
  const parts = segments.filter(s => s.end > a && s.start < b);
  return { picked, hasMedia, rate: parts.length && parts.every(s => s.rate === parts[0].rate) ? parts[0].rate : null };
};
let seed=129;
const rand=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/2**32);
const med=xs=>xs.toSorted((a,b)=>a-b)[xs.length>>1];
for(const size of [1,16,63,64,512,2048]) {
  const segments = Array.from({length:size},(_,i)=>({start:i/2,end:i/2+((i%3)? .3125:.5),
     rate:[1,.5,1.5,2][Math.floor(i/16)%4]}));
  const current = buildRangeSelection(segments);
  const times=[-10,0, Infinity, NaN, ...segments.flatMap(s=>[s.start,s.end,s.end-.001,s.end+.001])];
  const queries = times.flatMap((t,i)=>[[t,t],[t,t+1],[t-.2,t],[t,times[(i+17)%times.length]]]);
  for(const s of segments) queries.push([s.start,s.end]);
  for(let n=0;n<12000;n++) {
    const a = rand()*(size/2+2)-1, b = rand()*(size/2+2)-1;
    queries.push([a,b]);
  }
  for(const [a,b] of queries) assert.deepEqual(current(a,b),old(segments,a,b),[size,a,b]);
  if (size!==512 && size!==16) continue;
  const batch=Array.from({length:100000},(_,i)=>queries[i%queries.length]);
  const run=mode=>{
    const start=performance.now(), lookup=mode==='old'?((a,b)=>old(segments,a,b)):buildRangeSelection(segments);
    let checksum=0;
    for(const [a,b] of batch) {
      const {picked,hasMedia,rate}=lookup(a,b);
      checksum+=(hasMedia?10:0)+picked+(rate??0);
    }
    return [performance.now()-start,checksum];
  };
  const expected=run('old')[1];run('index');
  const rows={old:[],index:[]};
  for(let i=0;i<7;i++) for(const mode of i%2?['index','old']:['old','index']) {
    const [ms,sum]=run(mode);
    assert.equal(sum,expected);
    rows[mode].push(ms);
  }
  console.log(JSON.stringify({segments:size,selections:batch.length,oldMs:med(rows.old),newMs:med(rows.index)}));
}
console.log('RANGE SELECTION QA COMPLETE');
