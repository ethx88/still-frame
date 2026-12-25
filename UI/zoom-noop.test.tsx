import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort,api=origin+"/api/";
const zooms=[
  {start:.25,end:.875,x:.5,y:.5,scale:2},
  {start:1.5,end:2.125,x:.25,y:.75,scale:1.5},
  {start:2.75,end:3.25,x:.6,y:.4,scale:1.75},
];
const initial={title:"Zoom",screen:"screen.mov",duration:4,
  segments:[{start:0,end:1,rate:1},{start:1.25,end:2.25,rate:2},{start:2.5,end:3.5,rate:.5}],
  zooms,style:{aspect:"source"},captions:[]};
async function setup(platform:"linux"|"web"){
  let project=initial,draft=false;
  const source={phase:"editing",projectId:"sample",sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  const status=()=>({...source,project,preview:draft?
    {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}});
  const app=await open("./main.tsx",{platform,width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"preview"]:()=>{draft=true;return {body:{...source,project,preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{
      const next=JSON.parse(req.body!).project;
      if(JSON.stringify(next)!==JSON.stringify(project))draft=false;
      project=next;return {body:status()};
    }
  }});
  await app.waitFor("editor");await app.press("tab-Zoom");await app.press("next-zoom");
  return app;
}
const saves=(app:App)=>app.requests().filter(r=>r.method==="POST"&&r.url===api+"project").map(r=>JSON.parse(r.body!).project.zooms);
for(const platform of ["web","linux"] as const)test("Reapplying the selected Zoom range keeps Draft and transport ("+platform+")",async()=>{
  const app=await setup(platform);
  await app.press("render-preview");await app.waitFor("Rendered draft");
  await app.type("timecode","0.375");await app.submit("timecode");await app.press("play");
  for(let i=0;i<2;i++){
    await app.press("zoom-range");await app.wait(1500);
    expect(app.shows("Rendered draft")).toBe(true);
    expect(app.shows("Pause")).toBe(true);
    expect(app.shows("00:00.25 – 00:00.87")).toBe(true);
    expect(app.enabled("draft")).toBe(true);
    expect(app.enabled("save")).toBe(false);
    expect(app.enabled("undo")).toBe(false);
    expect(saves(app)).toEqual([]);
  }
  await app.press("next-zoom");
  await app.type("timecode","1.625");await app.submit("timecode");
  await app.press("mark-in");await app.press("zoom-range");await app.waitFor("Project saved.");
  expect(saves(app)).toEqual([[zooms[0],{...zooms[1],start:1.625},zooms[2]]]);
  expect(app.shows("Source · frame guide")).toBe(true);
  await app.press("undo");await app.wait(1500);
  expect(saves(app)).toEqual([[zooms[0],{...zooms[1],start:1.625},zooms[2]],zooms]);
  expect(app.enabled("redo")).toBe(true);
});

test("Repeating the actual source focus placement is not an edit; a real coordinate change remains undoable",async()=>{
  const app=await setup("linux");
  const box=app.layout("focus-canvas")!;
  const position={x:box.width*.36,y:box.height*.64};
  await app.press("focus-canvas",{position});
  await app.waitFor("Project saved.");
  const changed=saves(app);expect(changed.length).toBe(1);
  expect(Math.abs(changed[0][0].x-.36)<.01).toBe(true);
  expect(Math.abs(changed[0][0].y-.64)<.01).toBe(true);
  expect(changed[0][1]).toEqual(zooms[1]);expect(changed[0][2]).toEqual(zooms[2]);
  await app.press("play");
  await app.press("focus-canvas",{position});
  await app.wait(1500);
  expect(app.shows("Pause")).toBe(true);
  expect(saves(app)).toEqual(changed);
  await app.press("undo");await app.wait(1500);
  expect(saves(app)).toEqual([changed[0],zooms]);
});
