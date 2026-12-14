import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
import { buildCaptionPreview } from '../UI/caption-preview.mjs';

let seed=721;
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/2**32);
const scan=cues=>t=>cues.find(c=>c.start<=t&&t<c.end)?.text??'';
function previous(cues) {
  if(!cues.every((c,i,list)=>!i||list[i-1].end<=c.start))return scan(cues);
  return t=>{
    let lo=0,hi=cues.length;
    while(lo<hi) {
      const mid=(lo+hi)>>>1;
      if(cues[mid].start<=t)lo=mid+1;
      else hi=mid;
    }
    return lo&&t<cues[lo-1].end?cues[lo-1].text:'';
  };
}
function verify(cues) {
  const lookup=buildCaptionPreview(cues), reference=scan(cues);
  const times=[-1,0,Infinity,NaN,...cues.flatMap(c=>[c.start-.0001,c.start,c.end-.0001,c.end]),
    ...Array.from({length:2000},()=>rand()*cues.length*.7)];
  for(const t of times) assert.equal(lookup(t),reference(t),`t=${t}`);
}
const regular=Array.from({length:3000},(_,i)=>({start:i*.6,end:i*.6+.56,text:`line ${i}`}));
const sparse=regular.map((c,i)=>({...c,end:c.end+(i%10===0?.3:0)}));
const overlapping=regular.map((c,i)=>({...c,start:Math.floor(i/3)*.6,end:Math.floor(i/3)*.6+.1+rand()*4}));
for(const n of [0,8,63,64,3000]) for(const cues of [regular,sparse,overlapping]) {
  verify(cues.slice(0,n));verify(cues.slice(0,n).reverse());
}
const shuffled=overlapping.slice();[shuffled[1],shuffled[1800]]=[shuffled[1800],shuffled[1]];verify(shuffled);
const median=x=>x.sort((a,b)=>a-b)[x.length>>1];
for(const [k,cues] of Object.entries({regular,sparse,overlapping})) {
  const times=Array.from({length:125000},()=>rand()*cues.at(-1).end);
  const run=mode=>{
    const begin=performance.now(), f=mode==='old'?previous(cues):buildCaptionPreview(cues);
    let sum=0;
    for(const t of times) {const s=f(t);sum+=s.length?s.charCodeAt(s.length-1):0;}
    return [performance.now()-begin,sum];
  };
  const rows={old:[],index:[]}; let ref=run('old')[1];run('index');
  for(let i=0;i<5;i++) for(const m of i%2?['index','old']:['old','index']) {
    const [ms,sum]=run(m);assert.equal(sum,ref);rows[m].push(ms);
  }
  console.log(k,JSON.stringify({queries:times.length,previousMs:median(rows.old),indexMs:median(rows.index)}));
}
console.log('CAPTION PREVIEW INDEX QA COMPLETE');
