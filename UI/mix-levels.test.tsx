import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
async function mix(fail=false) {
  const project={title:"Demo",duration:5,screen:"screen.mov",mic:"mic.m4a",segments:[{start:0,end:5,rate:1}],
    captions:[],zooms:[],style:{systemVolume:1,micVolume:1}};
  const state={phase:"editing",projectId:"demo",project,exportSlot:"1".repeat(32),preview:{state:"idle"},export:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:state}),
    ["POST "+api+"project"]:req=>fail?{delay:700,status:507,body:{error:"Save failed."}}:
      {delay:700,body:{...state,project:JSON.parse(req.body!).project}},
    ["POST "+api+"preview"]:()=>({delay:200,body:{...state,preview:{state:"running",progress:0.47}}}),
    ["POST "+api+"export"]:req=>{
      const {requestId,exportSlot}=JSON.parse(req.body!);
      return {delay:200,body:{...state,export:{state:"running",progress:0.47,requestId,requestSlot:exportSlot}}};
    },
  }});
  await app.waitFor("editor"); await app.press("tab-Mix");
  return app;
}
function levels(app:App,enabled:boolean,system=1,mic=1) {
  for(const id of ["system","mic"]){
    const thumb=app.accessibility("role:adjustable["+(id==="system"?"System audio":"Microphone")+"]");
    expect(thumb?.disabled).toBe(!enabled);
    expect(thumb?.value).toBe(String(id==="system"?system:mic));
    for(const suffix of ["-plus","-minus"]) expect(app.enabled(id+suffix)).toBe(enabled);
  }
}
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST");

for(const job of ["export","preview"]) test("Mix levels lock while requesting and running "+job,async()=>{
  const app=await mix();
  levels(app,true);
  await app.press(job==="export"?"export-gif":"render-preview");
  expect(app.shows("Updating project…")).toBe(true);
  levels(app,false);
  await app.waitFor("render-progress");
  levels(app,false);
  expect(await app.press("system-plus").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.press("tab-Frame");
  expect(app.enabled("padding-plus")).toBe(false);
  await app.press("tab-Mix");
  await app.wait(1200);
  levels(app,true);
  expect(app.enabled("undo")).toBe(false);
  expect(posts(app).map(r=>r.url)).toEqual([api+job]);
});

for(const fail of [false,true]) test("Mix levels forget an in-progress drag when autosave starts, "+(fail?"error":"success"),async()=>{
  const app=await mix(fail);
  await app.press("system-plus");
  await app.press("mic-minus");
  levels(app,true,1.05,0.95);
  await app.dragAndHold("role:adjustable[Microphone]",{x:52});
  expect(app.shows("95%")).toBe(false);
  await app.waitFor("Saving…");
  levels(app,false,1.05,0.95);
  expect(app.shows("95%")).toBe(true);
  if(fail) await app.drop();
  await app.waitFor(fail?"Save failed.":"Project saved.");
  if(!fail) await app.drop();
  await app.wait(1200);
  levels(app,true,1.05,0.95);
  expect(app.enabled("save")).toBe(fail);
  expect(posts(app).map(r=>r.url)).toEqual([api+"project"]);
  const {systemVolume,micVolume}=JSON.parse(posts(app)[0].body!).project.style;
  expect([systemVolume,micVolume]).toEqual([1.05,0.95]);
});


test("Mix levels accept a new drag and keep bounds after an autosave",async()=>{
  const app=await mix();
  await app.press("mic-plus");
  await app.waitFor("Project saved.");
  await app.drag("role:adjustable[System audio]",{x:-125});
  expect(app.enabled("system-minus")).toBe(false);
  expect(app.enabled("system-plus")).toBe(true);
  await app.waitFor("Saving…"); await app.waitFor("Project saved.");
  expect(app.enabled("system-minus")).toBe(false);
  expect(app.enabled("system-plus")).toBe(true);
  expect(posts(app).map(r=>JSON.parse(r.body!).project.style.systemVolume)).toEqual([1,0]);
  await app.press("system-plus");
  levels(app,true,0.05,1.05);
});

