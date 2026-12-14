import {expect, open, test, type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const frame={shadow:true,gradient:false,cursor:true,clicks:true};
const camera={"camera-visible":true,mirror:true,"camera-avoid":false};
async function demo(saveFails=false) {
  const project={title:"Demo",screen:"screen.mov",camera:"camera.mov",events:"events.json",duration:5,
    segments:[{start:0,end:5,rate:1}],captions:[],zooms:[],style:{}};
  const state={phase:"editing",projectId:"demo",project,preview:{state:"idle"},export:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:state}),
    ["POST "+api+"project"]:req=>saveFails ? {delay:800,status:507,body:{error:"Save failed."}} :
      {delay:800,body:{...state,project:JSON.parse(req.body!).project}},
    ["POST "+api+"preview"]:{delay:250,body:{...state,preview:{state:"running",progress:0.47}}},
    ["POST "+api+"export"]:{delay:250,body:{...state,export:{state:"running",progress:0.47}}},
  }});
  await app.waitFor("editor");
  return app;
}
function switches(app:App,expected:Record<string,boolean>,enabled:boolean){
  for(const [id,checked] of Object.entries(expected)){
    const node=app.accessibility(id);
    expect(node?.role).toBe("switch");
    expect(node?.checked).toBe(String(checked));
    expect(node?.disabled).toBe(!enabled);
    expect(app.enabled(id)).toBe(enabled);
  }
}
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST");

for(const task of ["export","preview"]) test("Appearance switches reflect the "+task+" lock across inspector tabs",async()=>{
  const app=await demo();
  switches(app,frame,true);
  await app.press(task==="export"?"export-gif":"render-preview");
  expect(app.shows("Updating project…")).toBe(true);
  switches(app,frame,false);
  await app.waitFor("render-progress");
  switches(app,frame,false);
  expect(app.enabled("padding-plus")).toBe(true);
  await app.press("tab-Mix");
  switches(app,camera,false);
  expect(await app.press("mirror").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.wait(1400);
  switches(app,camera,true);
  await app.press("tab-Frame");
  switches(app,frame,true);
  expect(app.enabled("undo")).toBe(false);
  expect(posts(app).map(r=>r.url)).toEqual([api+task]);
});

for(const fail of [false,true]) test("Appearance edits accepted before autosave unlock on "+(fail?"failure":"success"),async()=>{
  const app=await demo(fail);
  await app.press("tab-Mix");
  await app.press("mirror");
  await app.wait(100);
  await app.press("camera-visible");
  const changed={...camera,mirror:false,"camera-visible":false};
  switches(app,changed,true);
  await app.waitFor("Saving…");
  switches(app,changed,false);
  expect(await app.press("camera-visible").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.press("tab-Frame"); switches(app,frame,false);
  await app.waitFor(fail?"Save failed.":"Project saved.");
  await app.wait(1200);
  switches(app,frame,true);
  await app.press("tab-Mix"); switches(app,changed,true);
  expect(app.enabled("save")).toBe(fail);
  expect(posts(app).map(r=>r.url)).toEqual([api+"project"]);
  expect(JSON.parse(posts(app)[0].body!).project.style).toMatchObject({showCamera:false,mirrorCamera:false,shadow:true});
});

