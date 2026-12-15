import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const idle={phase:"idle",export:{state:"idle"},preview:{state:"idle"}};
const tracked = (kind:string, start:number, end:number) => ({
  start:0, end:6, kind, x:.1, y:.2, width:.2, height:.2,
  tracking:{keyframes:[{t:0,x:.1,y:.2},{t:end,x:.1,y:.2}],lost:[{start,end}]},
});

async function load(ranges:number[][],segments=[{start:0,end:6,rate:1}]) {
  let editing=false;
  let project={title:"Tracking-gap fixture",screen:"screen.mov",duration:6,segments,style:{},
    masks:ranges.map(([a,b],i)=>tracked(i===0?"highlight":"solid",a,b))};
  const current=()=>({...idle, phase:"editing", projectId:"fixture", project,
    sourceUrl:"http://127.0.0.1:"+bridgePort+"/media/source/fixture.mov"});
  const app=await open("./main.tsx",{platform:"linux",width:1130,height:790,clock:{},network:{
    [api+"status"]:()=>({body:editing?current():idle}),
    [api+"projects"]:{body:{projects:[{id:"fixture",title:project.title,duration:6,updatedAt:"2026-12-15T00:00:00Z"}]}},
    ["POST "+api+"open"]:()=>{editing=true;return {body:current()};},
    ["POST "+api+"project"]:(r)=>{project=JSON.parse(r.body ?? "{}").project;return {body:current()};},
  }});
  await app.waitFor("On this Mac"); await app.press("projects");
  await app.waitFor("open-fixture"); await app.press("open-fixture");
  const selected=(ordinal:number,t:string,lost:boolean)=>{
    expect(app.texts()).toContain(ordinal+" / 2");
    expect(app.texts()).toContain("00:"+t+" / 00:06.00");
    expect(app.shows("lost-screen")).toBe(lost);
  };
  return {app,selected,seek:async(t:string)=>{await app.type("timecode",t);await app.submit("timecode");},
    review:()=>app.press("review-gap"),
    mutations:()=>app.requests().filter(r=>r.method==="POST").map(r=>r.url)};
}

for(const [title,a,b,first,second,lost] of [
  ["nested",[1,5],[2,2.4],"03.00","02.20",false],
  ["same start",[2,4],[2,2.4],"03.00","02.20",false],
  ["same midpoint",[1,5],[2,4],"03.00","03.00",true],
  ["same interval",[1,5],[1,5],"03.00","03.00",true],
  ["disjoint",[1,2],[3,4],"01.50","03.50",false],
] as const) {
  test("global gap Review visits both masks: "+title,async()=>{
    const {review,selected,mutations}=await load([[...a],[...b]]);
    await review();selected(1,first,lost);
    await review();selected(2,second,true);
    await review();selected(1,first,lost);
    expect(mutations()).toEqual([api+"open"]);
  });
}

test("global gap Review resets on explicit same-time seek, Source, playback and Inspect",async()=>{
  const {app,review,seek,selected,mutations}=await load([[1,5],[2,2.4]]);
  await review();selected(1,"03.00",false);
  await seek("3");await review();selected(1,"03.00",false);
  await app.press("source");await review();selected(1,"03.00",false);
  await app.press("play"); await app.press("play");await review();selected(1,"03.00",false);
  await app.press("mask-review-gap");selected(1,"03.00",false);
  await review();selected(1,"03.00",false);
  await seek("1.5");await review();selected(2,"02.20",true);
  await review();selected(1,"03.00",false);
  expect(mutations()).toEqual([api+"open"]);
});

test("global Review visits each retained fragment of one gap and clears on path edit/Undo",async()=>{
  const {app,review,selected,mutations}=await load([[1,5],[3.1,3.4]],[{start:0,end:2,rate:1},{start:3,end:6,rate:1}]);
  expect(app.texts()).toContain("3 tracking gaps");
  await review();selected(1,"01.50",false);
  await review();selected(1,"04.00",false);
  await review();selected(2,"03.25",true);
  await review();selected(1,"01.50",false);
  await review();selected(1,"04.00",false);
  await app.press("clear-tracking");
  await app.press("undo");
  await review();selected(1,"01.50",false);
  // The immediate Undo restored the initial document before autosave.
  expect(mutations()).toEqual([api+"open"]);
});

