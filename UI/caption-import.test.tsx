import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/", input="caption-input", draft="Chưa áp dụng";
const srt="1\n00:00:00,200 --> 00:00:00,800\nThay thế";
const cues=Array.from({length:5},(_,i)=>({start:i,end:i+.6,text:"Cue "+i}));
const replaceDescription=(dirty:boolean)=>
  "The SRT file will replace this project's existing captions." +
  (dirty?" Replacing also discards the current unapplied caption edit.":"") +
  " Import reads SRT timestamps as Source time. An Edited time export belongs with its matching rendered video.";
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST").map(r=>[r.url.slice(api.length),JSON.parse(r.body!)]);

async function editor(options:{empty?:boolean,wrong?:boolean,many?:boolean}={}) {
  const project={duration:5,screen:"screen.mov",segments:[{start:0,end:1,rate:1},{start:2,end:5,rate:2}],
    style:{},zooms:[],captions:options.empty?[]:cues};
  const state={phase:"editing",projectId:"demo",preview:{state:"idle"},export:{state:"idle"},project};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:state}),
    ["POST "+api+"project"]:r=>({delay:500,body:{...state,project:JSON.parse(r.body!).project}}),
    ["POST "+api+"captions/import"]:r=>JSON.parse(r.body!).srt!==srt ?
      {status:400,body:{error:"Invalid SRT cue timestamp."}} :
      {delay:600,body:{...state,projectId:options.wrong?"other":"demo",
        project:{...project,captions:options.many?cues.map(c=>({...c,text:'Thay thế'})):[{start:.2,end:.8,text:"Thay thế"}]}}},
  }});
  await app.waitFor("editor");
  await app.press("tab-Text"); await app.press("paste-srt"); await app.type("srt-input",srt);
  if(!options.empty){
    for(let i=0;i<3;i++) await app.press("next-caption");
    await app.clear(input); await app.type(input,draft);
  }
  return app;
}
function retained(app:App) {
  expect(app.value(input)).toBe(draft);
  expect(app.shows("3 / 5")).toBe(true);
  expect(app.shows("Source range: 00:02.00 – 00:02.60")).toBe(true);
  expect(app.shows("00:02.00 / 00:05.00")).toBe(true);
  expect(app.enabled("undo")).toBe(false);
}

test("Cancel, close and invalid SRT keep the selected cue and pending text; only success resets",async()=>{
  const app=await editor();
  for(const reply of ["Cancel",null]){
    app.onDialog(()=>reply); await app.press("import-srt"); await app.wait(1300);
    expect(app.dialogs()[app.dialogs().length-1]).toMatchObject({
      title:"Replace captions?",message:replaceDescription(true),buttons:["Cancel","Replace"]});
    retained(app);
    expect(app.value("srt-input")).toBe(srt);
    expect(app.shows("Caption not applied. Use Text → Update cue.")).toBe(true);
    expect(posts(app)).toEqual([]);
  }
  app.onDialog(()=>"Replace");
  await app.clear("srt-input"); await app.type("srt-input","bad"); await app.press("import-srt");
  await app.waitFor("Invalid SRT cue timestamp."); retained(app);
  await app.clear("srt-input"); await app.type("srt-input",srt); await app.press("import-srt");
  expect(app.enabled("import-srt")).toBe(false);
  retained(app);
  await app.waitFor("Captions imported.");
  expect(app.value(input)).toBe(""); expect(app.shows("New cue")).toBe(true);
  expect(app.enabled("undo")).toBe(true);
  await app.press("next-caption"); expect(app.value(input)).toBe("Thay thế");
  expect(app.shows("Source range: 00:00.20 – 00:00.80")).toBe(true);
  await app.wait(1300);
  expect(posts(app)).toEqual([["captions/import",{srt:"bad"}],["captions/import",{srt}]]);
});

test("Clean Replace names Source import and the matching Edited video",async()=>{
  const app=await editor();
  await app.clear(input); await app.type(input,"Cue 2");
  app.onDialog(()=>"Cancel"); await app.press("import-srt"); await app.wait(1300);
  expect(app.dialogs()).toMatchObject([{title:"Replace captions?",
    message:replaceDescription(false),buttons:["Cancel","Replace"]}]);
  expect(app.value(input)).toBe("Cue 2");
  expect(app.value("srt-input")).toBe(srt);
  expect(app.shows("3 / 5")).toBe(true);
  expect(app.shows("Source range: 00:02.00 – 00:02.60")).toBe(true);
  expect(app.enabled("undo")).toBe(false);
  expect(posts(app)).toEqual([]);
});

for(const text of ["",draft]) test("First SRT does not discard a New cue: "+(text?"pending":"empty"),async()=>{
  const app=await editor({empty:true});
  if(text) await app.type(input,text);
  await app.press("import-srt"); await app.wait(1450);
  expect(app.dialogs()).toEqual([]);
  expect(app.shows("1 cue")).toBe(true);
  expect(app.shows("New cue")).toBe(true);
  expect(app.value(input)).toBe(text);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
});

for(const change of ["caption","range","selection","srt"]) test("Replace expires during an unrelated save: "+change,async()=>{
  const app=await editor();
  await app.type("project-title","Demo");
  app.onDialog(()=>"Replace"); await app.press("import-srt"); await app.wait(50);
  expect(app.shows("Updating project…")).toBe(true);
  if(change==="caption") await app.type(input,"!");
  if(change==="range") await app.press("select-all");
  if(change==="selection") await app.press("next-caption");
  if(change==="srt") await app.type("srt-input","!");
  await app.wait(1500);
  expect(app.shows("5 cues")).toBe(true);
  expect(posts(app).map(([name])=>name)).toEqual(["project"]);
  expect(posts(app)[0][1].project.captions).toEqual(cues);
  if(change==="selection") {
    // An intercepted cue switch expires the earlier import decision without
    // discarding the still-pending text or opening a competing modal.
    expect(app.value(input)).toBe(draft);
    expect(app.shows("3 / 5")).toBe(true);
    expect(app.dialogs().length).toBe(1);
  }
});

test("Typing after POST stays a New draft on its latest range, never bound to a replacement",async()=>{
  const app=await editor({many:true});
  app.onDialog(()=>"Replace"); await app.press("import-srt"); await app.wait(50);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
  await app.press("select-all"); await app.type(input,"!");
  await app.wait(1450);
  expect(app.shows("New cue")).toBe(true);
  expect(app.shows("Source range: 00:00.00 – 00:05.00")).toBe(true);
  expect(app.value(input)).toBe(draft+"!");
  expect(app.shows("Delete")).toBe(false);
  expect(app.shows("Add cue")).toBe(true);
  expect(posts(app)).toEqual([["captions/import",{srt}]]);
});

test("An unexpected project in an SRT response is not success",async()=>{
  const app=await editor({wrong:true});
  app.onDialog(()=>"Replace"); await app.press("import-srt"); await app.wait(1450);
  retained(app);
  expect(app.shows("Captions imported.")).toBe(false);
});
