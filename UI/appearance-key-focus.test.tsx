import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const borders=[
  {tab:"Frame",field:"border-color",label:"Border",key:"borderWidth"},
  {tab:"Mix",field:"camera-color",label:"Camera border",key:"cameraBorderWidth"},
] as const;
type Border = (typeof borders)[number];

async function editor(border: Border, platform:"web"|"macos"="web") {
  let project={title:"Synthetic video",screen:"screen.mov",camera:"camera.mov",duration:4,
    segments:[{start:0,end:4,rate:1}],style:{borderWidth:9,cameraBorderWidth:9},captions:[],zooms:[]};
  const status=()=>({phase:"editing",projectId:"a",project,preview:{state:"idle"},export:{state:"idle"}});
  const writes:number[]=[];
  let fail=false;
  const app=await open("./main.tsx",{platform,width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"project"]:req=>{
      const {project:next,projectId}=JSON.parse(req.body!);
      expect(projectId).toBe("a");
      writes.push(next.style[border.key]);
      if(fail) { fail=false; return {delay:650,status:503,body:{error:"Synthetic save failed."}}; }
      project=next;
      return {delay:650,body:status()};
    },
  }});
  await app.waitFor("editor");
  await app.press("tab-"+border.tab);
  // From the input back through + and onto the Web slider's actual thumb.
  const focus=async()=>{
    await app.type(border.field,"#123456");
    await app.keyboard.press("shift+tab");
    await app.keyboard.press("shift+tab");
  };
  return {app,writes,focus,reject:()=>{fail=true;}};
}

for(const border of borders) test("Web "+border.label+" keeps keyboard focus only through its own scheduled save",async()=>{
  const {app,writes,focus}=await editor(border);
  await focus();
  await app.keyboard.press("right");
  await app.waitFor("Saving…");
  expect(app.accessibility("label:"+border.label+" · Saving")?.disabled).toBe(false);
  await app.keyboard.press("right"); // locked: not queued on completion
  await app.waitFor("Project saved.");
  await app.keyboard.press("right");
  await app.waitFor("Project saved.");
  expect(writes).toEqual([10,11]);
});

test("A remounted Frame slider does not own the old key save",async()=>{
  const border=borders[0], {app,writes,focus}=await editor(border);
  await focus();await app.keyboard.press("right");
  await app.waitFor("Saving…");
  await app.press("tab-Mix");await app.press("tab-Frame");
  expect(app.accessibility("label:Border")?.disabled).toBe(true);
  expect(app.accessibility("label:Border · Saving")).toBeNull();
  await app.waitFor("Project saved.");
  await app.keyboard.press("right");await app.wait(1450);
  expect(writes).toEqual([10]);
});

test("A rejected appearance key save does not retry or drop the next explicit key",async()=>{
  const border=borders[0], {app,writes,focus,reject}=await editor(border);
  await focus();reject();await app.keyboard.press("right");
  await app.waitFor("Synthetic save failed.");
  await app.wait(1450);
  expect(writes).toEqual([10]);
  expect(app.enabled("save")).toBe(true);
  await app.keyboard.press("right");
  await app.waitFor("Project saved.");
  expect(writes).toEqual([10,11]);
});

test("Native fixture still disables the appearance slider while saving",async()=>{
  const border=borders[0], {app,writes}=await editor(border,"macos");
  await app.scroll("inspector-scroll",600);
  await app.press("frame-border-plus");
  await app.waitFor("Saving…");
  expect(app.accessibility("label:Border")?.disabled).toBe(true);
  expect(app.accessibility("label:Border · Saving")).toBeNull();
  await app.waitFor("Project saved.");
  expect(writes).toEqual([10]);
});
