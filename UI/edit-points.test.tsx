import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";
import type {Segment} from "../Core/timeline.mjs";

const origin="http://127.0.0.1:"+bridgePort;
const api=origin+"/api/";
async function editor(duration:number,segments:Segment[]) {
  const source={phase:"editing",projectId:"sample",project:{screen:"screen.mov",duration,segments,
    style:{},captions:[],zooms:[]},sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  let preview=false;
  const app=await open("./main.tsx",{platform:"macos",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:{...source,preview:preview?
      {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}}}),
    ["POST "+api+"preview"]:()=>{preview=true;return {body:{...source,preview:{state:"running"}}};}
  }});
  await app.waitFor("editor");
  return app;
}
async function jump(app:App,time:number) {
  await app.type("timecode",String(time)); await app.submit("timecode");
}
function at(app:App,clock:string,draft:boolean) {
  expect(app.shows(clock)).toBe(true);
  expect(app.shows(draft?"Rendered draft":"Source · frame guide")).toBe(true);
  expect(app.enabled("split")).toBe(false);
}

test("Prev/next choose strict retained starts across touching clips, gaps and trim, never a deleted end",async()=>{
  const app=await editor(2,[
    {start:.125,end:.375,rate:2},{start:.375,end:.625,rate:.5},
    {start:1,end:1.25,rate:1},{start:1.250000001,end:1.500000001,rate:4}
  ]);
  const before=app.requests().length;
  expect(app.enabled("prev-cut")).toBe(false);
  for (const t of ["00:00.12","00:00.37","00:01.00","00:01.25"]) {
    await app.press("next-cut"); at(app,t+" / 00:02.00",false);
  }
  expect(app.enabled("next-cut")).toBe(false);
  await jump(app,1.25); // The exact left edge of a one-nanosecond deletion.
  expect(app.enabled("next-cut")).toBe(true);
  await app.press("next-cut");
  expect(app.enabled("next-cut")).toBe(false);
  await jump(app,2);
  for (const t of ["00:01.25","00:01.00","00:00.37","00:00.12"]) {
    await app.press("prev-cut"); at(app,t+" / 00:02.00",false);
  }
  expect(app.enabled("prev-cut")).toBe(false);
  expect(app.requests().length).toBe(before);
  await app.press("render-preview"); await app.waitFor("Rendered draft");
  const ready=app.requests().length;
  at(app,"00:00.00 / 00:00.93",true);
  for (const t of ["00:00.12","00:00.62","00:00.87"]) {
    await app.press("next-cut"); at(app,t+" / 00:00.93",true);
  }
  expect(app.enabled("next-cut")).toBe(false);
  for (const t of ["00:00.62","00:00.12","00:00.00"]) {
    await app.press("prev-cut"); at(app,t+" / 00:00.93",true);
  }
  expect(app.enabled("prev-cut")).toBe(false);
  expect(app.enabled("undo")).toBe(false);
  expect(app.requests().length).toBe(ready);
});

test("96 mixed-rate clips: exact seam vs either side, narrow transport, range and draft preserved",async()=>{
  const app=await editor(48,Array.from({length:96},(_,i)=>({
    start:i*.5,end:i*.5+.25,rate:[.5,1,2,4][i%4]
  })));
  for (const id of ["prev-cut","back","play","forward","next-cut","mute-player"])
    expect(app.layout(id)?.clipped).toBe(false);
  await jump(app,2); await app.press("mark-in"); await jump(app,26); await app.press("mark-out");
  for (const draft of [false,true]) {
    if(draft) { await app.press("render-preview"); await app.waitFor("Rendered draft"); }
    const ready=app.requests().length;
    const center=draft?11.25:24;
    const stamps=draft?["00:11.18","00:11.25","00:11.75"]:["00:23.50","00:24.00","00:24.50"];
    const duration=draft?"00:22.50":"00:48.00";
    for (const [offset,button,index] of [
      [-1/32,"next-cut",1],[0,"next-cut",2],[1/32,"prev-cut",1],[0,"prev-cut",0]
    ] as const) {
      await jump(app,center+offset);
      await app.press(button);
      at(app,stamps[index]+" / "+duration,draft);
    }
    await jump(app,draft?22.5:48);
    expect(app.enabled("next-cut")).toBe(false);
    await app.press("prev-cut");
    at(app,(draft?"00:22.43":"00:47.50")+" / "+duration,draft);
    expect(app.enabled("next-cut")).toBe(false);
    expect(app.shows("00:02.00 – 00:26.00")).toBe(true);
    expect(app.enabled("undo")).toBe(false);
    expect(app.enabled("save")).toBe(false);
    expect(app.requests().length).toBe(ready);
  }
});

test("A lone clip has no cut controls until split; undo and redo change available starts",async()=>{
  const app=await editor(12,[{start:1,end:11,rate:1}]);
  for(const t of [0,12,5]) {
    await jump(app,t);
    expect(app.enabled("prev-cut")).toBe(false);
    expect(app.enabled("next-cut")).toBe(false);
  }
  await app.press("split");
  await app.press("prev-cut"); at(app,"00:01.00 / 00:12.00",false);
  await app.press("undo");
  expect(app.enabled("next-cut")).toBe(false);
  await app.press("redo");
  await app.press("next-cut"); at(app,"00:05.00 / 00:12.00",false);
  await app.press("forward"); expect(app.shows("00:06.00 / 00:12.00")).toBe(true);
  await app.press("back"); at(app,"00:05.00 / 00:12.00",false);
});
