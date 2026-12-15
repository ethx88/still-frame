import {expect, open, test, type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const frame={shadow:true,gradient:false,cursor:true,clicks:true};
const camera={"camera-visible":true,mirror:true,"camera-avoid":false};
async function demo(saveFails=false,style={}) {
  const project={title:"Demo",screen:"screen.mov",camera:"camera.mov",events:"events.json",duration:5,
    segments:[{start:0,end:5,rate:1}],captions:[],zooms:[],style};
  const state={phase:"editing",projectId:"demo",project,exportSlot:"1".repeat(32),preview:{state:"idle"},export:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:state}),
    ["POST "+api+"project"]:req=>saveFails ? {delay:800,status:507,body:{error:"Save failed."}} :
      {delay:800,body:{...state,project:JSON.parse(req.body!).project}},
    ["POST "+api+"preview"]:{delay:250,body:{...state,preview:{state:"running",progress:0.47}}},
    ["POST "+api+"export"]:req=>{
      const {requestId,exportSlot}=JSON.parse(req.body!);
      return {delay:250,body:{...state,export:{state:"running",progress:0.47,requestId,requestSlot:exportSlot}}};
    },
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
const filterIds=["filter-none","filter-mono","filter-warm"];
function filters(app:App,selected:string,enabled:boolean){
  for(const id of filterIds){
    expect(app.enabled(id)).toBe(enabled);
    expect(app.accessibility("id:"+id)?.disabled).toBe(!enabled);
  }
  expect(app.accessibility("id:filter-"+selected)?.selected).toBe(true);
}


for(const task of ["export","preview"]) test("Appearance switches reflect the "+task+" lock across inspector tabs",async()=>{
  const app=await demo();
  switches(app,frame,true);
  filters(app,"none",true);
  await app.press(task==="export"?"export-gif":"render-preview");
  expect(app.shows("Updating project…")).toBe(true);
  switches(app,frame,false);
  await app.waitFor("render-progress");
  switches(app,frame,false);
  filters(app,"none",false);
  expect(await app.press("filter-mono").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  expect(app.enabled("padding-plus")).toBe(false);
  await app.press("tab-Mix");
  switches(app,camera,false);
  expect(await app.press("mirror").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.wait(1400);
  switches(app,camera,true);
  await app.press("tab-Frame");
  switches(app,frame,true);
  expect(app.enabled("undo")).toBe(false);
  filters(app,"none",true);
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

for(const fail of [false,true]) test("Frame filters cannot activate during "+(fail?"rejected":"successful")+" autosave",async()=>{
  const app=await demo(fail);
  filters(app,"none",true);
  await app.press("shadow");
  await app.waitFor("Saving…");
  filters(app,"none",false);
  expect(await app.press("filter-mono").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.waitFor(fail?"Save failed.":"Project saved.");
  await app.wait(1200);
  filters(app,"none",true);
  expect(app.enabled("save")).toBe(fail);
  expect(posts(app).map(r=>r.url)).toEqual([api+"project"]);
  const edit=JSON.parse(posts(app)[0].body!).project;
  expect(edit.style).toMatchObject({shadow:false,effect:"none"});
  await app.press("filter-mono");
  filters(app,"mono",true);
  if(!fail){
    await app.waitFor("Saving…");
    await app.waitFor("Project saved.");
    expect(JSON.parse(posts(app)[1].body!).project.style).toMatchObject({shadow:false,effect:"mono"});
  }
});

test("Frame and camera controls lock without blocking color typing or navigation",async()=>{
  const app=await demo(false,{borderWidth:2,cameraBorderWidth:2,backgroundGradient:"#6357A9"});
  await app.press("render-preview");
  await app.waitFor("render-progress");
  const locked=(ids:string[],levels:string[])=>{
    for(const id of ids) expect(app.enabled(id)).toBe(false);
    for(const label of levels) expect(app.accessibility("role:adjustable["+label+"]")?.disabled).toBe(true);
  };
  locked(["id:aspect-4:5","swatch-57488D","corners-plus","padding-minus","frame-border-plus","cursor-size-plus","smoothing-minus"],
    ["Padding","Corners","Border","Cursor size","Smoothing"]);
  for(const id of ["gradient-color","border-color","click-color","camera-color"]){
    if(id==="camera-color"){
      await app.press("tab-Mix");
      locked(["cam-top-left","camera-rounded","camera-size-plus","camera-border-minus"],["Camera size","Camera border"]);
    }
    await app.type(id,"#ad17c9");
    await app.submit(id);
    expect(app.value(id)).toBe("#ad17c9");
    expect(app.enabled(id+"-apply")).toBe(false);
  }
  await app.wait(1400);
  expect(posts(app).map(r=>r.url)).toEqual([api+"preview"]);
  expect(app.enabled("camera-color-apply")).toBe(true);
  expect(app.enabled("undo")).toBe(false);
  await app.submit("camera-color");
  await app.waitFor("Project saved.");
  expect(JSON.parse(posts(app)[1].body!).project.style.cameraBorderColor).toBe("#AD17C9");
});

test("A background draft survives busy Return and rejected swatch; only explicit Apply writes it",async()=>{
  const app=await demo();
  await app.press("id:aspect-4:5");
  await app.waitFor("Saving…");
  await app.type("hex","#08edc7");
  await app.submit("hex");
  expect(app.value("hex")).toBe("#08edc7");
  expect(app.enabled("set-hex")).toBe(false);
  expect(await app.press("swatch-57488D").then(()=>"accepted",e=>e.code)).toBe("ERR_NSH_TEST_DISABLED");
  await app.waitFor("Project saved.");
  await app.wait(1300);
  expect(app.value("hex")).toBe("#08edc7");
  expect(posts(app).length).toBe(1);
  await app.press("set-hex");
  expect(app.value("hex")).toBe("");
  await app.waitFor("Saving…"); await app.waitFor("Project saved.");
  expect(posts(app).map(r=>JSON.parse(r.body!).project.style.background)).toEqual(["#19253D","#08EDC7"]);
});

for(const camera of [false,true]) test((camera?"Camera size":"Padding")+" drops the old drag across a save",async()=>{
  const app=await demo();
  if(camera) await app.press("tab-Mix");
  await app.press(camera?"cam-top-left":"id:aspect-4:5");
  const control=camera?"role:adjustable[Camera size]":"role:adjustable[Padding]";
  await app.dragAndHold(control,{x:52});
  await app.waitFor("Saving…");
  expect(app.accessibility(control)?.disabled).toBe(true);
  await app.waitFor("Project saved.");
  await app.drop(); await app.wait(1300);
  expect(app.accessibility(control)?.value).toBe(camera?"0.23":"0.08");
  expect(posts(app).length).toBe(1);
  expect(JSON.parse(posts(app)[0].body!).project.style).toMatchObject({cameraScale:0.23,padding:0.08});
});
