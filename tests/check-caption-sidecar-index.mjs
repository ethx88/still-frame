import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {formatEditedSrt} from '../subtitles.mjs';
const old=(await import(pathToFileURL(resolve(process.argv[2],'subtitles.mjs')))).formatEditedSrt;
let seed=42;
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/2**32);
const segments=Array.from({length:512},(_,i)=>({start:i*2+.2,end:i*2+1.6,rate:[.5,1,1.5,2][i%4]}));
const captions=Array.from({length:3000},(_,i)=>{
 let t=rand()*1023;
 if(i%30===0)t=segments[i%512].end;
 return {start:t,end:t+(i%31===0?40:rand()*1.7+.01),text:`Dấu Việt ${i} — 🎬`};
});
const med=a=>a.sort((x,y)=>x-y)[a.length>>1];
for (const s of [[],segments.slice(0,64),segments,segments.toReversed()]) {
  for (const c of [[],captions.slice(0,64),captions,captions.toReversed()]) {
    assert.equal(formatEditedSrt({segments:s,captions:c}),old({segments:s,captions:c}));
  }
}
const project={segments,captions};
const text=old(project);assert.equal(formatEditedSrt(project),text);
const times={old:[],index:[]};
for(let i=0;i<11;i++) for(const m of i%2?['index','old']:['old','index']) {
  const start=performance.now();
  const actual=(m==='old'?old:formatEditedSrt)(project);
  times[m].push(performance.now()-start);
  assert.equal(actual,text);
}
console.log(JSON.stringify({cuts:segments.length,cues:captions.length,bytes:Buffer.byteLength(text),
   previousMs:med(times.old),indexMs:med(times.index)}));
console.log('SIDECAR CAPTION INDEX QA COMPLETE');
