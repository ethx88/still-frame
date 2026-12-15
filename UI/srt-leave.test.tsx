import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const srt="1\n00:00:00,200 --> 00:00:00,800\nBản thử 🌿", newer=srt+" mới";
const cue={start:1,end:3,text:"Đã lưu"};
const imported=[{start:.2,end:.8,text:"Bản thử 🌿"}];
const warning="SRT not imported. Use Text → Import from text.";
const srtPrompt="Discard unimported SRT text?", cuePrompt="Discard unapplied caption changes?";
const discard="Discard and continue";
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST").map(r=>[r.url.slice(api.length),JSON.parse(r.body!)]);

async function editor(options:{listDelay?:number;importDelay?:number;importError?:boolean}={}) {
  const source={duration:5,screen:"screen.mov",segments:[{start:0,end:5,rate:1}],
    style:{aspect:"source"},zooms:[]};
  const projects={A:{...source,title:"A",captions:[cue]},B:{...source,title:"B",captions:[] as typeof imported}};
  let current:"A"|"B"="A";
  function status() {
    return {phase:"editing",projectId:current,project:projects[current],preview:{state:"idle"},export:{state:"idle"}};
  }
  const app=await open("./main.tsx",{platform:"web",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    [api+"projects"]:()=>({delay:options.listDelay,body:{projects:Object.keys(projects).map(id=>({id,title:id,duration:5,updatedAt:"2026-12-15"}))}}),
    ["POST "+api+"open"]:r=>{current=JSON.parse(r.body!).id; return {body:status()};},
    ["POST "+api+"captions/import"]:r=>{
      expect(JSON.parse(r.body!)).toEqual({srt});
      if(options.importError) return {status:503,body:{error:"Import unavailable."}};
      projects[current]={...projects[current],captions:imported};
      return {delay:options.importDelay,body:status()};
    },
  }});
  async function paste() {
    await app.press("tab-Text"); await app.press("paste-srt");
  }
  async function write(text:string) {
    await app.clear("srt-input");
    if(text) await app.type("srt-input",text);
  }
  await app.waitFor("editor"); await paste();
  return {app,paste,write,projects};
}

test("Typed SRT is local; Stay or dismiss keeps it; explicit discard affects one editor only",async()=>{
  const {app,paste,write,projects}=await editor();
  await write(srt);
  expect(app.shows(warning)).toBe(true);
  await app.press("next-caption");
  await app.press("tab-Frame");
  await app.press("projects");
  expect(app.dialogs()).toMatchObject([{title:srtPrompt,buttons:["Stay",discard]}]);
  await app.press("tab-Text");
  expect(app.value("srt-input")).toBe(srt);
  expect(app.value("caption-input")).toBe(cue.text);
  app.onDialog(()=>null);
  await app.keyboard.press("mod+o");
  expect(app.value("srt-input")).toBe(srt);
  expect(app.value("caption-input")).toBe(cue.text);
  expect(posts(app)).toEqual([]);
  app.onDialog(()=>discard);
  await app.press("projects"); await app.waitFor("open-B");
  await app.press("open-B"); await app.waitFor("editor"); await paste();
  expect(app.value("srt-input")).toBe("");
  await app.press("projects"); await app.waitFor("open-A");
  await app.press("open-A"); await app.waitFor("editor"); await paste();
  expect(app.value("srt-input")).toBe("");
  expect(app.dialogs().map(d=>d.title)).toEqual([srtPrompt,srtPrompt,srtPrompt]);
  expect(projects.A.captions).toEqual([cue]); expect(projects.B.captions).toEqual([]);
  expect(posts(app)).toEqual([["open",{id:"B"}],["open",{id:"A"}]]);
});

test("A staged SRT is protected; ordinary cue notice and dialog stay first",async()=>{
  const {app}=await editor();
  await app.press("next-caption"); await app.type("caption-input"," thêm");
  app.onPick(()=>[{name:"Synthetic.srt",data:new TextEncoder().encode(srt)}]);
  await app.press("choose-srt");
  await app.waitFor("File loaded. Review it before importing.");
  expect(app.shows("Caption not applied. Use Text → Update cue.")).toBe(true);
  await app.press("projects");
  expect(app.dialogs()).toMatchObject([{title:cuePrompt,buttons:["Stay",discard]}]);
  expect(app.value("caption-input")).toBe(cue.text+" thêm");
  expect(app.value("srt-input")).toBe(srt);
  expect(posts(app)).toEqual([]);
});

test("Projects checks new text after the list reply, but blank and cleared buffers do not warn",async()=>{
  const {app,write}=await editor({listDelay:650});
  await app.press("projects");
  await app.waitFor("Loading projects…");
  await write(srt);
  await app.wait(700);
  expect(app.dialogs().map(d=>d.title)).toEqual([srtPrompt]);
  expect(app.value("srt-input")).toBe(srt);
  await write("   ");
  expect(app.shows(warning)).toBe(false);
  await app.press("projects"); await app.waitFor("open-A");
  expect(app.dialogs().map(d=>d.title)).toEqual([srtPrompt]);
  expect(posts(app)).toEqual([]);
});

test("Replace cancellation and an import rejection do not acknowledge the draft",async()=>{
  const {app,write,projects}=await editor({importError:true});
  await write(srt);
  app.onDialog(()=>"Cancel"); await app.press("import-srt");
  expect(posts(app)).toEqual([]);
  app.onDialog(()=>"Replace"); await app.press("import-srt");
  await app.waitFor("Import unavailable.");
  expect(app.value("srt-input")).toBe(srt);
  app.onDialog(()=>"Stay"); await app.press("projects");
  expect(app.dialogs().map(d=>d.title)).toEqual(["Replace captions?","Replace captions?",srtPrompt]);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
  expect(projects.A.captions).toEqual([cue]);
});

test("Confirmed explicit import clears its text and permits normal Projects navigation",async()=>{
  const {app,write,projects}=await editor();
  await write(srt); app.onDialog(()=>"Replace"); await app.press("import-srt");
  await app.waitFor("Captions imported.");
  expect(app.value("srt-input")).toBe("");
  expect(app.shows(warning)).toBe(false);
  await app.press("projects"); await app.waitFor("open-A");
  expect(app.dialogs().map(d=>d.title)).toEqual(["Replace captions?"]);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
  expect(projects.A.captions).toEqual(imported);
});

test("An acknowledged reply does not clear or acknowledge text entered after dispatch",async()=>{
  const {app,write,projects}=await editor({importDelay:650});
  await write(srt); app.onDialog(()=>"Replace"); await app.press("import-srt");
  await app.waitFor("Updating project…");
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
  await write(newer);
  await app.wait(700);
  expect(app.shows(warning)).toBe(true);
  expect(app.value("srt-input")).toBe(newer);
  app.onDialog(()=>"Stay"); await app.press("projects");
  expect(app.dialogs().map(d=>d.title)).toEqual(["Replace captions?",srtPrompt]);
  expect(projects.A.captions).toEqual(imported);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
});
