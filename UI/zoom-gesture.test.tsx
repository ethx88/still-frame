import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const zooms=[
  {start:0.25,end:1.5,x:0.5,y:0.5,scale:1.75},
  {start:2.5,end:3.5,x:0.75,y:0.35,scale:2},
];
async function setup(fail=false){
  const project={title:"Horizon",screen:"screen.mov",duration:4,
    segments:[{start:0,end:4,rate:1}],captions:[],zooms,style:{}};
  const state={phase:"editing",projectId:"demo",project,preview:{state:"idle"},export:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:state}),
    ["POST "+api+"project"]:req=>fail?{delay:650,status:507,body:{error:"Save failed."}}:
      {delay:650,body:{...state,project:JSON.parse(req.body!).project}},
    ["POST "+api+"preview"]:{delay:350,body:state},
  }});
  await app.waitFor("editor");
  await app.press("tab-Zoom");
  await app.press("next-zoom");
  return app;
}
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST");
const magnification="role:adjustable[Magnification]";
const vertical="role:adjustable[Vertical focus]";

for(const fail of [false,true]) test("Zoom drag spanning "+(fail?"failed":"successful")+" autosave cannot commit",async()=>{
  const app=await setup(fail);
  await app.press("zoom-scale-plus");
  await app.dragAndHold(vertical,{x:50});
  expect(app.shows("76%")).toBe(true);
  await app.waitFor("Saving…");
  for(const id of ["zoom-scale","zoom-x","zoom-y"]){
    expect(app.enabled(id+"-plus")).toBe(false);
    expect(app.enabled(id+"-minus")).toBe(false);
  }
  expect(app.accessibility(vertical)?.value).toBe("0.5");
  await app.waitFor(fail?"Save failed.":"Project saved.");
  await app.drop();
  await app.wait(1300);
  expect(app.accessibility(vertical)?.value).toBe("0.5");
  expect(posts(app).map(r=>JSON.parse(r.body!).project.zooms)).toEqual([[{...zooms[0],scale:2},zooms[1]]]);
});

test("A new same-target Zoom drag saves once and Undo restores both zooms",async()=>{
  const app=await setup();
  await app.drag(magnification,{x:50});
  const actual=Number(app.accessibility(magnification)?.value);
  expect(actual).toBeGreaterThan(1.75);
  await app.waitFor("Project saved.");
  await app.press("undo");
  await app.wait(2000);
  expect(posts(app).map(r=>JSON.parse(r.body!).project.zooms)).toEqual([[{...zooms[0],scale:actual},zooms[1]],zooms]);
});

test("Zoom sliders cannot change an edit across a preview lock",async()=>{
  const app=await setup();
  await app.dragAndHold(vertical,{x:50});
  expect(app.shows("76%")).toBe(true);
  await app.press("render-preview");
  expect(app.shows("Updating project…")).toBe(true);
  expect(app.accessibility(vertical)?.value).toBe("0.5");
  expect(app.enabled("zoom-y-plus")).toBe(false);
  await app.wait(900);
  await app.drop();
  await app.wait(1300);
  expect(posts(app).map(r=>r.url)).toEqual([api+"preview"]);
  expect(app.enabled("undo")).toBe(false);
  expect(app.enabled("zoom-y-plus")).toBe(true);
});

test("A Zoom drag belongs to its original selection",async()=>{
  const app=await setup();
  await app.dragAndHold(magnification,{x:50});
  expect(app.shows("3.5×")).toBe(true);
  await app.press("next-zoom");
  expect(app.shows("2 / 2")).toBe(true);
  await app.drop();
  await app.wait(1300);
  expect(app.accessibility(magnification)?.value).toBe("2");
  expect(posts(app)).toEqual([]);
});

for (const key of ["enter", "space"]) test("Web Zoom: Tab skips the pointer-placement canvas before "+key,async()=>{
  let project={title:"Horizon",screen:"screen.mov",duration:4,
    segments:[{start:0,end:2,rate:1},{start:2.5,end:4,rate:1}],captions:[],zooms,style:{}};
  const status=()=>({phase:"editing",projectId:"demo",project,
    sourceUrl:"http://127.0.0.1:"+bridgePort+"/media/source/sample.mov",
    preview:{state:"idle"},export:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"web",width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"project"]:req=>{project=JSON.parse(req.body!).project;return {body:status()};},
  }});
  await app.waitFor("editor");
  await app.press("tab-Zoom");
  await app.press("next-zoom");
  await app.type("timecode","8");await app.clear("timecode");
  await app.keyboard.press("tab"); // Render preview
  await app.keyboard.press("tab"); // Timeline
  await app.keyboard.press("tab"); // Prev cut, not pointer-placement canvas
  await app.keyboard.press(key);
  await app.wait(1500);
  expect(app.shows("00:00.00 / 00:04.00")).toBe(true);
  expect(posts(app)).toEqual([]);
});
