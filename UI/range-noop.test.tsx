import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
async function editor(count:number,mixed=false) {
  const clips=Array.from({length:count},(_,i)=>({start:i*.5,end:i*.5+.25,rate:mixed&&i>=count/2?2:1}));
  const source={phase:"editing",projectId:"sample",sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  let project={screen:"screen.mov",duration:count*.5,segments:clips,style:{aspect:"source"},captions:[],zooms:[]};
  let draft=false;
  const status=()=>({...source,project,preview:draft?
    {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"preview"]:()=>{draft=true;return {body:{...source,project,preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{project=JSON.parse(req.body!).project;draft=false;return {body:status()};}
  }});
  await app.waitFor("editor");
  return {app,clips};
}
const writes=(app:App)=>app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project.segments);
const range=(app:App)=>app.texts().find(t=>t.includes(" – "));
async function render(app:App) {
  await app.press("render-preview");await app.waitFor("Rendered draft");
}
async function jump(app:App,t:number,tabs=0) {
  await app.type("timecode",String(t));await app.submit("timecode");
  if(tabs) await app.clear("timecode");
  for(let i=0;i<tabs;i++) await app.keyboard.press("tab");
}

for (const n of [96,200]) {
  test("Changing Range then choosing its existing speed keeps Draft and playback ("+n+" clips)",async()=>{
    const {app}=await editor(n);
    await render(app);await jump(app,10.125);
    const all=range(app);
    await app.drag("label:In point",{x:72},{hold:0});
    await app.drag("label:Out point",{x:-82},{hold:0});
    const selected=range(app);
    expect(selected!==all).toBe(true);
    expect(app.accessibility("id:speed-1")?.selected).toBe(true);
    await app.press("play");await app.press("speed-1");await app.wait(1500);
    expect(app.shows("Rendered draft")).toBe(true);
    expect(app.shows("Pause")).toBe(true);
    expect(app.shows("00:10.12 / "+(n===96?"00:24.00":"00:50.00"))).toBe(true);
    expect(range(app)).toBe(selected);
    expect(app.enabled("undo")).toBe(false);
    expect(writes(app)).toEqual([]);
  });

  test("Trim keeping all media and S at a disabled Split point leave the selection and Draft intact ("+n+" clips)",async()=>{
    const {app}=await editor(n);
    await render(app);await jump(app,10.125);
    const all=range(app);
    await app.press("trim");
    expect(range(app)).toBe(all);
    expect(app.enabled("save")).toBe(false);
    await jump(app,10,2); // timecode -> Refresh draft -> player
    expect(app.enabled("split")).toBe(false);
    await app.keyboard.press("s");await app.wait(1500);
    expect(range(app)).toBe(all);
    expect(app.shows("Rendered draft")).toBe(true);
    expect(app.shows("00:10.00 / "+(n===96?"00:24.00":"00:50.00"))).toBe(true);
    expect(writes(app)).toEqual([]);
    await app.keyboard.press("right");await app.keyboard.press("s");await app.waitFor("Project saved.");
    expect(writes(app).map(s=>s.length)).toEqual([n+1]);
  });
}

test("Mixed and changed speeds, undo/redo and actual Trim still save once each",async()=>{
  const {app,clips}=await editor(96,true);
  const one=clips.map(s=>({...s,rate:1})), two=clips.map(s=>({...s,rate:2}));
  const edit=async(id:string)=>{await app.press(id);await app.waitFor("Project saved.");};
  await edit("speed-1");expect(writes(app)).toEqual([one]);
  await edit("speed-2");await edit("undo");
  await render(app);await jump(app,10.125);
  await app.press("speed-1");await app.wait(1400);
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.enabled("redo")).toBe(true);
  expect(writes(app)).toEqual([one,two,one]);
  await edit("redo");await jump(app,20.5);await app.press("mark-in");await edit("trim");
  expect(writes(app)).toEqual([one,two,one,two,two.slice(41)]);
});

test("One short source clip: no write at the existing speed, and a real rate change still applies",async()=>{
  const {app,clips}=await editor(1);
  await jump(app,.125);await app.press("speed-1");await app.wait(1400);
  expect(app.shows("00:00.12 / 00:00.50")).toBe(true);
  expect(writes(app)).toEqual([]);
  await app.press("speed-2");await app.waitFor("Project saved.");
  expect(writes(app)).toEqual([[{...clips[0],rate:2}]]);
});

