import {expect,open,test} from "nsh/test";
import {DEFAULT_STYLE,type ProjectStyle} from "../Core/timeline.mjs";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
async function editor(count:number,style:ProjectStyle) {
  const segments=Array.from({length:count},(_,i)=>({start:i*.5,end:i*.5+.25,rate:1}));
  const initial={duration:count*.5,screen:"screen.mov",camera:"camera.mov",segments,style,zooms:[],captions:[]};
  const source={phase:"editing",projectId:"sample",sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  let project=initial,draft=false;
  const status=()=>({...source,project,preview:draft?
    {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"preview"]:()=>{draft=true;return {body:{...source,project,preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{project=JSON.parse(req.body!).project;draft=false;return {body:status()};}
  }});
  await app.waitFor("editor");
  const writes=()=>app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project);
  return {app,writes,initial};
}

for(const n of [96,512]) test("Existing frame and camera settings keep Draft and transport: "+n+" cuts",async()=>{
  // Older projects may omit values that the inspector supplies by default.
  const {app,writes,initial}=await editor(n,n===96?{}:{...DEFAULT_STYLE});
  await app.press("render-preview");await app.waitFor("Rendered draft");
  await app.type("timecode","10.125");await app.submit("timecode");await app.press("mark-in");
  const before=app.requests().length;
  const retained=async(playing:boolean)=>{
    expect(app.enabled("save")).toBe(false);
    await app.wait(1500);
    expect(app.requests().length).toBe(before);
    expect(app.enabled("undo")).toBe(false);
    expect(app.enabled("draft")).toBe(true);
    expect(app.shows("Rendered draft")).toBe(true);
    expect(app.shows(playing?"Pause":"Play")).toBe(true);
    expect(app.shows("00:10.12 / "+(n===96?"00:24.00":"02:08.00"))).toBe(true);
    expect(app.shows("00:20.12 – "+(n===96?"00:48.00":"04:16.00"))).toBe(true);
  };
  await app.press("id:aspect-16:9");await retained(false);
  await app.press("swatch-19253D");await retained(false);
  await app.type("hex","#19253D");await app.press("set-hex");await retained(false);
  expect(app.value("hex")).toBe("");
  await app.press("play");
  await app.scroll("inspector-scroll",400);
  await app.press("filter-none");await retained(true);
  await app.press("tab-Mix");await app.scroll("inspector-scroll",-800);
  await app.press("cam-bottom-right");await retained(true);
  await app.scroll("inspector-scroll",800);
  await app.press("camera-circle");await retained(true);

  await app.press("tab-Frame");await app.scroll("inspector-scroll",-800);
  const changed={...initial,style:{...DEFAULT_STYLE,aspect:"4:5"}};
  await app.press("id:aspect-4:5");await app.waitFor("Project saved.");
  expect(app.enabled("draft")).toBe(false);
  expect(app.shows("Source · frame guide")).toBe(true);
  expect(app.shows("Play")).toBe(true);
  expect(writes()).toEqual([changed]);
  await app.press("undo");await app.wait(1500);
  expect(writes()).toEqual([changed,initial]);
  await app.press("id:aspect-16:9");await app.wait(1500);
  expect(app.enabled("redo")).toBe(true);
  expect(writes()).toEqual([changed,initial]);
});

test("A different stored hex spelling still commits; actual color and camera changes still save",async()=>{
  const {app,writes}=await editor(96,{...DEFAULT_STYLE,background:"#19253d"});
  for(const id of ["swatch-19253D","swatch-256463","undo","tab-Mix","cam-top-left","undo"]) {
    await app.press(id);await app.wait(1500);
  }
  expect(writes().map(p=>[p.style.background,p.style.cameraPosition])).toEqual([
    ["#19253D","bottom-right"],["#256463","bottom-right"],["#19253D","bottom-right"],
    ["#19253D","top-left"],["#19253D","bottom-right"]
  ]);
});
