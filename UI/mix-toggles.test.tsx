import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const noise="denoise-mic", level="normalize-audio";
async function openMix(rejectFirst=false) {
  const project={title:"Demo",duration:5,screen:"screen.mov",mic:"mic.m4a",segments:[{start:0,end:5,rate:1}],
    captions:[],zooms:[],style:{micNoiseReduction:false,normalizeAudio:false}};
  const state={phase:"editing",projectId:"demo",project,preview:{state:"idle"},export:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:{body:state},
    ["POST "+api+"project"]:req=>{
      if(rejectFirst) {
        rejectFirst=false;
        return {delay:700,status:507,body:{error:"Save failed."}};
      }
      return {delay:700,body:{...state,project:JSON.parse(req.body!).project}};
    },
  }});
  await app.waitFor("editor");
  await app.press("tab-Mix");
  return app;
}
function switches(app:App,enabled:boolean,reduce:boolean,normalize:boolean) {
  for(const id of [noise,level]){
    expect(app.enabled(id)).toBe(enabled);
    const node=app.accessibility(id);
    expect(node?.role).toBe("switch");
    expect(node?.checked).toBe(String(id===noise?reduce:normalize));
    expect(node?.disabled).toBe(!enabled);
  }
}
function writes(app:App) {
  return app.requests().filter(r=>r.method==="POST").map(r=>{
    expect(r.url).toBe(api+"project");
    const style=JSON.parse(r.body!).project.style;
    return [style.micNoiseReduction,style.normalizeAudio];
  });
}

for(const fail of [false,true]) test("Mix audio switches lock only in flight and recover on "+(fail?"error":"success"),async()=>{
  const app=await openMix(fail);
  await app.press(noise);
  switches(app,true,true,false);
  await app.waitFor("Saving…");
  switches(app,false,true,false);
  const code=await app.press(level).then(()=>"accepted",e=>e.code);
  expect(code).toBe("ERR_NSH_TEST_DISABLED");
  await app.waitFor(fail?"Save failed.":"Project saved.");
  await app.wait(1200);
  switches(app,true,true,false);
  expect(app.enabled("save")).toBe(fail);
  expect(app.shows("Wait until the current job finishes before editing.")).toBe(false);
  expect(writes(app)).toEqual([[true,false]]);
  await app.press(level);
  switches(app,true,true,true);
  await app.waitFor("Project saved.");
  expect(writes(app)).toEqual([[true,false],[true,true]]);
});

test("Mix audio accepts the second intent before autosave and shares the in-flight lock with Frame",async()=>{
  const app=await openMix();
  await app.press(level); switches(app,true,false,true);
  await app.wait(100);
  await app.press(level); switches(app,true,false,false);
  await app.waitFor("Saving…");
  switches(app,false,false,false);
  await app.press("tab-Frame");
  expect(app.enabled("shadow")).toBe(false);
  await app.waitFor("Project saved.");
  expect(app.enabled("shadow")).toBe(true);
  await app.press("tab-Mix");
  switches(app,true,false,false);
  expect(writes(app)).toEqual([[false,false]]);
});

