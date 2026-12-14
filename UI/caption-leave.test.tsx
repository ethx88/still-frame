import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const original="Mốc khi mở", typed="Chữ đang sửa";
const cue={start:1,end:3,text:original};
const discard="Discard and continue";
const count=(app:App,name:string)=>app.requests().filter(r=>r.url===api+name).length;

async function editor(opts:{delay?:"list"|"save";fail?:"list"|"save"}={}) {
  let project={title:"Demo",duration:5,screen:"screen.mov",segments:[{start:0,end:5,rate:1}],
    captions:[cue],style:{aspect:"source"},zooms:[]};
  const status=()=>({phase:"editing",projectId:"A",project,sourceUrl:origin+"/media/source/a.mov",
    export:{state:"idle"},preview:{state:"idle"}});
  const app=await open("./main.tsx",{width:1000,height:660,platform:"linux",clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    [api+"projects"]:()=>opts.fail==="list" ? {status:503,body:{error:"List unavailable."}} :
      {delay:opts.delay==="list"?1500:0,body:{projects:[{id:"A",title:project.title,duration:5,updatedAt:"2026-01-01"}]}},
    ["POST "+api+"project"]:req=>{
      if(opts.fail==="save") return {status:507,body:{error:"Disk full."}};
      project=JSON.parse(req.body!).project;
      return {delay:opts.delay==="save"?1500:0,body:status()};
    },
    ["POST "+api+"open"]:()=>({body:status()}),
  }});
  const select=()=>app.press("captions",{position:{x:app.layout("captions")!.width*.25,y:12}});
  await app.waitFor("editor");
  await select();
  const write=async(value:string)=>{
    await app.clear("caption-input");
    if(value) await app.type("caption-input",value);
  };
  return {app,select,write,saved:()=>project.captions};
}

test("Projects defaults to Stay across tabs; Update applies the text and stops asking",async()=>{
  const {app,write,saved}=await editor();
  await write(typed);
  await app.press("tab-Frame"); await app.press("projects");
  expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay",discard]}]);
  await app.press("tab-Text");
  expect(app.value("caption-input")).toBe(typed);
  expect(app.shows("00:01.25 / 00:05.00")).toBe(true);
  expect(app.enabled("undo")).toBe(false);
  expect(count(app,"project")+count(app,"open")+count(app,"start")).toBe(0);
  await app.press("save-caption");
  await app.press("projects"); await app.waitFor("project-search");
  expect(app.dialogs().length).toBe(1);
  expect(count(app,"project")).toBe(1);
  expect(saved()).toEqual([{...cue,text:typed}]);
});

test("Closing the Mod+O prompt keeps a blanked cue; only explicit discard leaves",async()=>{
  const {app,write,select}=await editor();
  await write("");
  app.onDialog(()=>null);
  await app.keyboard.press("mod+o");
  expect(app.value("caption-input")).toBe("");
  expect(app.dialogs().length).toBe(1);
  app.onDialog(()=>discard);
  await app.keyboard.press("mod+o"); await app.waitFor("open-A");
  expect(app.dialogs().length).toBe(2);
  expect(count(app,"open")+count(app,"project")+count(app,"start")).toBe(0);
  await app.press("open-A"); await app.waitFor("editor"); await select();
  expect(app.value("caption-input")).toBe(original);
});

test("A late New cue while loading Projects is checked once, even after repeated shortcuts",async()=>{
  const {app,write}=await editor({delay:"list"});
  await app.press("new-caption");
  await app.press("projects");
  await app.waitFor("Loading projects…");
  await app.keyboard.press("mod+o");
  expect(app.enabled("New recording")).toBe(false);
  await write(typed);
  await app.wait(1600);
  expect(count(app,"projects")).toBe(1);
  expect(app.dialogs().length).toBe(1);
  expect(app.value("caption-input")).toBe(typed);
  expect(count(app,"project")+count(app,"open")+count(app,"start")).toBe(0);
});

test("New recording flushes only real edits, retains late input on Stay and never starts by itself",async()=>{
  const {app,write,saved}=await editor({delay:"save"});
  await app.type("project-title"," revision");
  await app.press("New recording");
  await app.waitFor("Preparing recorder…");
  await write(typed); await app.wait(1600);
  expect(app.value("caption-input")).toBe(typed);
  expect(app.dialogs().length).toBe(1);
  app.onDialog(()=>discard);
  await app.press("New recording"); await app.waitFor("load-sources");
  expect(app.dialogs().length).toBe(2);
  expect(saved()).toEqual([cue]);
  expect(count(app,"project")).toBe(1);
  expect(count(app,"sources")+count(app,"start")).toBe(0);
});

for(const fail of ["list","save"] as const) test("Failed "+fail+" keeps caption edits without prompting",async()=>{
  const {app,write}=await editor({fail});
  await write(typed);
  if(fail==="save") await app.type("project-title"," revision");
  await app.press("projects");
  await app.waitFor(fail==="save"?"Disk full.":"List unavailable.");
  expect(app.dialogs().length).toBe(0);
  expect(app.value("caption-input")).toBe(typed);
  expect(count(app,"open")+count(app,"start")).toBe(0);
});

test("Unchanged text and whitespace-only New captions leave without a prompt",async()=>{
  const {app,write,select}=await editor();
  await write(" "+original+" ");
  await app.press("projects"); await app.waitFor("open-A");
  await app.press("open-A"); await app.waitFor("editor"); await select();
  await app.press("new-caption"); await write("   ");
  await app.press("New recording"); await app.waitFor("load-sources");
  expect(app.dialogs().length).toBe(0);
  expect(count(app,"project")+count(app,"start")).toBe(0);
});
