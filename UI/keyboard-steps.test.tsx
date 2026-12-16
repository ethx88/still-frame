import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";
import type {Segment} from "../Core/timeline.mjs";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const scene=(base=1,rate=.5)=>Array.from({length:200},(_,i)=>({start:base+i,end:base+i+.25,rate:i?2:rate}));
async function editor(clips:Segment[],duration:number) {
  const state={phase:"editing",projectId:"sample",sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  let project={screen:"screen.mov",duration,segments:clips,style:{aspect:"source"},captions:[],zooms:[]};
  let draft=0;
  const status=()=>({...state,project,preview:draft?
    {state:"done",url:origin+"/media/preview/sample.mp4?rev="+draft}:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"preview"]:()=>{draft++;return {body:{...state,project,preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{project=JSON.parse(req.body!).project;draft=0;return {body:status()};}
  }});
  await app.waitFor("editor");
  return app;
}
const writes=(app:App)=>app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project.segments);
async function focusPlayer(app:App) {
  await app.clear("timecode");
  await app.keyboard.press("tab");await app.keyboard.press("tab");
}
async function jump(app:App,t:string) {
  await app.type("timecode",t);await app.submit("timecode");await focusPlayer(app);
}
async function steps(app:App,...counts:number[]) {
  for(const n of counts) for(let i=0;i<Math.abs(n);i++) await app.keyboard.press(n>0?"right":"left");
}
async function draft(app:App) {
  await app.press("render-preview");await app.waitFor("Edited preview ready.");
}

for (const [base,rate,count,range] of [
  [1,.5,15,"00:02.00 – 03:21.00"],[40,1.5,5,"00:41.00 – 04:00.00"]
] as const) {
  test("200 clips: "+count+" arrow steps choose the next kept start, not a mixed-rate sliver",async()=>{
    const clips=scene(base,rate),app=await editor(clips,base+200);
    // The 60 fps MP4 export option does not change the keyboard's 1/30 s unit.
    if(count===5) {await app.press("export-fps");await app.press("60 fps");}
    await draft(app);await jump(app,"0");await steps(app,count);await app.keyboard.press("i");
    expect(app.shows(range)).toBe(true);
    expect(app.accessibility("id:speed-2")?.selected).toBe(true);
    expect(app.enabled("split")).toBe(false);
    await app.keyboard.press("s");await app.press("speed-2");await app.wait(1400);
    expect(app.shows("Rendered draft")).toBe(true);
    expect(writes(app)).toEqual([]);
    await app.press("speed-1");await app.waitFor("Project saved.");
    expect(writes(app)).toEqual([[clips[0],...clips.slice(1).map(s=>({...s,rate:1}))]]);
  });
}

test("Reversals, Shift and clamps keep exact Draft steps in both directions",async()=>{
  const app=await editor(scene(),201);await draft(app);await jump(app,"0");
  await steps(app,6,-3,14,-2); // 15 net, passing the seam twice
  await app.keyboard.press("shift+right");await app.keyboard.press("shift+left");
  await app.keyboard.press("i");
  expect(app.shows("00:02.00 – 03:21.00")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await steps(app,-1,1,-1,1);
  expect(app.enabled("split")).toBe(false);
  await jump(app,"0.01");await steps(app,-1,1);
  expect(app.shows("00:00.03 / 00:25.37")).toBe(true);
  await jump(app,"25.37");await steps(app,1,-1);
  expect(app.shows("00:25.34 / 00:25.37")).toBe(true);
  expect(writes(app)).toEqual([]);
});

test("Typed, clicked, playback and mode changes rebase from the current player",async()=>{
  const app=await editor(scene(),201);await draft(app);await jump(app,"0");await steps(app,4);
  await jump(app,"0.2");await steps(app,1);
  expect(app.shows("00:00.23 / 00:25.37")).toBe(true);
  await app.press("next-cut");await focusPlayer(app);await steps(app,1);
  expect(app.shows("00:00.53 / 00:25.37")).toBe(true);
  await app.press("source");await focusPlayer(app);await steps(app,1);
  expect(app.shows("00:02.10 / 03:21.00")).toBe(true);
  await app.press("draft");await focusPlayer(app);await steps(app,1);
  expect(app.shows("00:00.58 / 00:25.37")).toBe(true);
  await app.press("play");await focusPlayer(app);await steps(app,1);
  expect(app.shows("Play")).toBe(true);
  expect(app.shows("00:00.61 / 00:25.37")).toBe(true);
  await draft(app);await focusPlayer(app);await steps(app,1);
  expect(app.shows("00:00.65 / 00:25.37")).toBe(true);
  expect(writes(app)).toEqual([]);
});

test("Source: exact endpoints stay closed, but tiny intentional edits and gaps are not snapped",async()=>{
  const clips=[{start:0,end:.5,rate:1},{start:.500000001,end:1,rate:1}];
  const app=await editor(clips,1);
  await jump(app,"0");await steps(app,15);
  expect(app.enabled("split")).toBe(false);
  await jump(app,"0.5000000005");
  expect(app.enabled("split")).toBe(false);
  await jump(app,"0.499999999");
  expect(app.enabled("split")).toBe(true);
  await app.keyboard.press("s");await app.waitFor("Project saved.");
  expect(writes(app)).toEqual([[{...clips[0],end:.499999999},{...clips[0],start:.499999999},clips[1]]]);
});

const shortAtCut: Segment[] = [
  {start:0,end:2.3,rate:1},
  {start:3.4,end:3.7,rate:1},
  {start:5.4,end:7.4,rate:1},
];

for (const dense of [false,true]) {
  test("Source: exact-grid arrow ticks cannot Split at the end of a short clip (" +
      (dense ? "indexed" : "linear") + ")",async()=>{
    const clips = dense ? [...shortAtCut,...scene(9)] : shortAtCut;
    const app=await editor(clips,dense ? 209 : 8);
    await draft(app);
    await app.press("source");
    await jump(app,"3.4");await steps(app,9);
    expect(app.enabled("split")).toBe(false);
    await app.keyboard.press("s");await app.wait(1400);
    expect(writes(app)).toEqual([]);
    expect(app.enabled("draft")).toBe(true);
    await steps(app,-1);
    expect(app.enabled("split")).toBe(true);
    await steps(app,1,-9);
    expect(app.enabled("split")).toBe(false);
    await jump(app,"4.4");await app.keyboard.press("shift+left");
    expect(app.enabled("split")).toBe(false);
    await app.keyboard.press("s");await app.wait(1400);
    expect(writes(app)).toEqual([]);
  });
}

test("Source: an off-grid keyboard origin still preserves an intended near-edge split",async()=>{
  const app=await editor(shortAtCut,8);
  const offGrid=3.399999999;
  await jump(app,String(offGrid));await steps(app,9);
  expect(app.enabled("split")).toBe(true);
  await app.keyboard.press("s");await app.waitFor("Project saved.");
  const t=offGrid+9/30;
  expect(writes(app)).toEqual([[
    shortAtCut[0],{...shortAtCut[1],end:t},{...shortAtCut[1],start:t},shortAtCut[2],
  ]]);
});

test("Source: keyboard clamps at both ends and reverses from the clamped position",async()=>{
  const app=await editor([{start:0,end:8,rate:1}],8);
  await jump(app,"0.1");await steps(app,-4);
  expect(app.shows("00:00.00 / 00:08.00")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await steps(app,1);
  expect(app.shows("00:00.03 / 00:08.00")).toBe(true);
  await jump(app,"7.9");await steps(app,4);
  expect(app.shows("00:08.00 / 00:08.00")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await steps(app,-1);
  expect(app.enabled("split")).toBe(true);
  expect(writes(app)).toEqual([]);
  await app.keyboard.press("s");await app.waitFor("Project saved.");
  expect(writes(app)).toEqual([[
    {start:0,end:239/30,rate:1},{start:239/30,end:8,rate:1},
  ]]);
});
