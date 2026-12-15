import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const error="Save unavailable.";
async function fixture() {
  let id="A";
  const sample=(title:string,aspect:string)=>({title,duration:5,screen:"screen.mov",
    segments:[{start:0,end:5,rate:1}],captions:[],zooms:[],style:{aspect}});
  const saved:Record<string,any>={A:sample("Demo A","16:9"),B:sample("Demo B","9:16")};
  const snapshot=()=>({phase:"editing",projectId:id,project:saved[id],
    sourceUrl:api.replace("api/","media/source/")+id,previewTitleStable:true,
    export:{state:"idle"},preview:{state:"idle"}});
  let delay=300, reject=true, dispatches=0, lists=0, opens=0;
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:snapshot()}),
    ["POST "+api+"open"]:r=>{
      ++opens;
      id=JSON.parse(r.body!).id;
      return {body:snapshot()};
    },
    [api+"projects"]:()=>{
      ++lists;
      return {body:{projects:Object.entries(saved).map(([id,p])=>({id,title:p.title,duration:p.duration,updatedAt:"2026-01-01"}))}};
    },
    ["POST "+api+"project"]:r=>{
      ++dispatches;
      const body=JSON.parse(r.body!);
      expect(body.projectId).toBe(id);
      if(reject) return {delay,status:503,body:{error}};
      saved[id]=body.project;
      return {delay,body:snapshot()};
    },
    ["POST "+api+"project-title"]:r=>{
      ++dispatches;
      const body=JSON.parse(r.body!);
      expect(body.projectId).toBe(id);
      if(reject) return {delay,status:503,body:{error}};
      saved[id]={...saved[id],title:body.title};
      return {delay,body:snapshot()};
    },
  }});
  await app.waitFor("editor");
  return {app,saved,count:()=>[dispatches,lists,opens],
    respond:(ms:number,fail:boolean)=>{delay=ms;reject=fail;}};
}

for(const ms of [250,1400]) test("Projects consumes this edit's timer after a "+ms+" ms failure",async()=>{
  const {app,saved,count,respond}=await fixture();
  respond(ms,true);
  await app.press("id:aspect-4:3");
  await app.press("projects");
  await app.wait(ms+150);
  await app.waitFor(error);
  expect(app.shows("editor")).toBe(true);
  expect(app.enabled("save")).toBe(true);
  expect(app.enabled("undo")).toBe(true);
  expect(saved.A.style.aspect).toBe("16:9");
  respond(0,false);
  await app.wait(1600);
  expect(count()).toEqual([1,0,0]);
  expect(app.shows(error)).toBe(true);
  await app.press("projects");
  await app.waitFor("open-B");
  expect(count()).toEqual([2,1,0]);
  expect(saved.A.style.aspect).toBe("4:3");
  await app.press("open-B");
  await app.waitFor("editor");
  expect(app.value("project-title")).toBe("Demo B");
  expect(app.enabled("undo")).toBe(false);
  expect(app.enabled("draft")).toBe(false);
  expect(saved.B.style.aspect).toBe("9:16");
  await app.wait(1300);
  expect(count()).toEqual([2,1,1]);
});

test("Save near the deadline consumes an in-flight timer but a new edit can autosave",async()=>{
  const {app,saved,count,respond}=await fixture();
  respond(270,false);
  await app.press("id:aspect-4:3");
  await app.wait(950);
  await app.press("save");
  await app.wait(420);
  await app.waitFor("Project saved.");
  expect(count()).toEqual([1,0,0]);
  expect(saved.A.style.aspect).toBe("4:3");
  respond(240,true);
  await app.press("id:aspect-1:1");
  await app.press("save");
  await app.wait(300);
  await app.waitFor(error);
  respond(0,false);
  await app.wait(1600);
  expect(count()).toEqual([2,0,0]);
  expect(saved.A.style.aspect).toBe("4:3");
  await app.press("id:aspect-4:5");
  await app.wait(1250);
  await app.waitFor("Project saved.");
  expect(count()).toEqual([3,0,0]);
  expect(saved.A.style.aspect).toBe("4:5");
});

test("Title-only save failure is not retried by the pre-existing debounce",async()=>{
  const {app,saved,count,respond}=await fixture();
  respond(200,true);
  await app.type("project-title"," revised");
  await app.press("save");
  await app.wait(300);
  await app.waitFor(error);
  respond(0,false);
  await app.wait(1350);
  expect(count()).toEqual([1,0,0]);
  expect(saved.A.title).toBe("Demo A");
  expect(app.value("project-title")).toBe("Demo A revised");
  await app.press("save");
  await app.waitFor("Project saved.");
  expect(count()).toEqual([2,0,0]);
  expect(saved.A.title).toBe("Demo A revised");
});

test("Lost save reply leaves local state dirty even when the disk write completed",async()=>{
  let committed=0;
  const project={title:"Demo",screen:"screen.mov",duration:5,segments:[{start:0,end:5,rate:1}],
    style:{aspect:"16:9"},captions:[],zooms:[]};
  const state={phase:"editing",projectId:"A",project,export:{state:"idle"},preview:{state:"idle"}};
  let saved=project;
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:{...state,project:saved}}),
    ["POST "+api+"project"]:r=>{
      ++committed;
      saved=JSON.parse(r.body!).project;
      return {error:"Synthetic save response lost"};
    },
  }});
  await app.waitFor("editor");
  await app.press("id:aspect-4:3");
  await app.press("save");
  await app.waitFor("Network request failed: Synthetic save response lost");
  await app.wait(1450);
  expect(committed).toBe(1);
  expect(saved.style.aspect).toBe("4:3");
  expect(app.enabled("save")).toBe(true);
  expect(app.shows("Project saved.")).toBe(false);
  expect(app.shows("Network request failed: Synthetic save response lost")).toBe(true);
});
