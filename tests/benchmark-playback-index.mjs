import assert from "node:assert/strict";
import {performance} from "node:perf_hooks";
import {buildPlaybackIndex,outputDuration,sourceToOutput,outputToSource,PLAYBACK_INDEX_MIN_SEGMENTS} from "../Core/timeline.mjs";

const rounds=5, queries=125000;
for (const n of [8,32,48,64,80,96,128,256,512,2048]) {
  const segments=Array.from({length:n},(_,i)=>({start:i*.45,end:i*.45+.32,rate:[0.75,1,1.5,2][i%4]}));
  const project={segments}, length=outputDuration(project);
  const indexed=n>=PLAYBACK_INDEX_MIN_SEGMENTS;
  let state=43;
  const random=()=>((state=Math.imul(state,1664525)+1013904223>>>0)/2**32);
  const source=Float64Array.from({length:queries},()=>random()*n*.45);
  const output=Float64Array.from({length:queries},()=>random()*length);
  function time(mode) {
    const start=performance.now();
    const index=mode==="index" && indexed ? buildPlaybackIndex(segments) : null;
    let sum=0;
    for (let i=0;i<queries;i++) {
      const a=index ? index.toOutput(source[i]) : sourceToOutput(project,source[i]);
      const b=index ? index.toSource(output[i]) : outputToSource(project,output[i]);
      sum+=(a??0)+b;
    }
    return [performance.now()-start,sum];
  }
  time("index");time("scan");
  const rows={scan:[],index:[]};
  let observed;
  for (let i=0;i<rounds;i++) {
    for (const mode of i%2 ? ["index","scan"] : ["scan","index"]) {
      const [ms,sum]=time(mode);
      if (observed===undefined) observed=sum;
      assert.equal(sum,observed);
      rows[mode].push(Math.round(ms*1000)/1000);
    }
  }
  const median=values=>values.toSorted((a,b)=>a-b)[Math.floor(values.length/2)];
  console.log(JSON.stringify({segments:n,lookups:2*queries,rounds,
    indexBytes:indexed?(n+1)*Float64Array.BYTES_PER_ELEMENT:0,
    medianMs:{scan:median(rows.scan),index:median(rows.index)}}));
}
