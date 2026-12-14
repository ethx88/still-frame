import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";
const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const input="caption-input", typed="  Bản đang soạn  ";
const saves=(app:App)=>app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project);
const notice=(app:App,part:string)=>app.texts().some(line=>line.includes(part));

async function editor(cuts:number,cues:number) {
  const segments=Array.from({length:cuts},(_,i)=>({start:i*2000/cuts,end:(i+1)*2000/cuts,rate:i%2===0?2:1}));
  const captions=Array.from({length:cues},(_,i)=>({start:i*2,end:i*2+1.5,text:"Câu thử "+(i+1)}));
  const initial={duration:2000,screen:"screen.mov",segments,captions,style:{aspect:"16:9"},zooms:[]};
  let project=initial,draft=false;
  const status=()=>({phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/demo.mov",
    export:{state:"idle"},preview:draft?{state:"done",url:origin+"/media/preview/demo.mp4"}:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    [api+"projects"]:{body:{projects:[]}},
    ["POST "+api+"preview"]:()=>{draft=true;return {body:{...status(),preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{project=JSON.parse(req.body!).project;draft=false;return {body:status()};}
  }});
  await app.waitFor("editor");
  const select=async()=>{
    await app.press("tab-Text"); await app.press("next-caption"); await app.press("next-caption");
    expect(app.value(input)).toBe(captions[1].text);
  };
  const jump=async(t:string)=>{ await app.type("timecode",t); await app.submit("timecode"); };
  const checkWrites=(n:number)=>{
    const writes=saves(app);
    expect(writes.length).toBe(n);
    for(const p of writes) expect(p.captions).toEqual(captions);
  };
  return {app,select,jump,initial,checkWrites};
}

for(const cuts of [96,512]) for(const kind of ["existing","blank","new"]) {
  test("Unrelated Undo and Redo keep pending "+kind+" caption, "+cuts+" cuts",async()=>{
    const {app,select,jump,initial,checkWrites}=await editor(cuts,1000);
    await app.press("id:aspect-4:5"); await app.waitFor("Project saved.");
    await app.press("render-preview"); await app.waitFor("Rendered draft"); await app.press("source");
    const before=app.requests().length;
    await select();
    if(kind==="new") await app.press("new-caption");
    await app.clear(input);
    if(kind!=="blank") await app.type(input,typed);
    const checkDraft=()=>{
      expect(app.value(input)).toBe(kind==="blank"?"":typed);
      expect(app.shows(kind==="new"?"New cue":"2 / 1000")).toBe(true);
      expect(app.shows("Source range: 00:02.25 – 00:03.50")).toBe(true);
      expect(app.enabled("save-caption")).toBe(kind!=="blank");
      expect(notice(app,kind==="new"?"Add cue.":kind==="blank"?"Use Text → Delete.":"Update cue.")).toBe(true);
    };
    await jump("2.25"); await app.press("mark-in"); await app.press("draft");
    await app.press("tab-Frame"); await app.press("tab-Text"); await app.wait(1400);
    checkDraft();
    expect(app.shows("00:01.12 / 25:00.00")).toBe(true);
    expect(app.requests().length).toBe(before);
    await app.press("undo"); await app.wait(1400); checkDraft();
    expect(app.shows("00:02.25 / 33:20.00")).toBe(true);
    expect(saves(app)[1]).toEqual(initial);
    await app.press("redo"); await app.wait(1400); checkDraft();
    expect(saves(app)[2]).toEqual(saves(app)[0]);
    expect(app.dialogs().length).toBe(0);
    await app.press("projects");
    expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay","Discard and continue"]}]);
    checkDraft(); checkWrites(3);
  });
}

test("Keyboard Undo keeps a small local draft; applying it then undoing really restores the cue",async()=>{
  const {app,select,jump,initial,checkWrites}=await editor(96,2);
  await app.press("id:aspect-4:5"); await app.waitFor("Project saved.");
  await select(); await app.clear(input); await app.type(input,typed);
  await jump("2.25"); await app.clear("timecode");
  await app.keyboard.press("tab"); await app.keyboard.press("enter"); await app.wait(1400);
  expect(app.enabled("redo")).toBe(true);
  expect(app.value(input)).toBe(typed);
  await app.keyboard.press("ctrl+shift+z"); await app.wait(1400);
  expect(app.value(input)).toBe(typed);
  checkWrites(3);
  await app.press("mark-in");
  await app.press("save-caption"); await app.wait(1400);
  const saved=saves(app)[3];
  expect(saved.captions[1]).toEqual({start:2.25,end:3.5,text:typed.trim()});
  await app.press("undo"); await app.wait(1400);
  expect(app.value(input)).toBe("");
  expect(app.shows("New cue")).toBe(true);
  expect(saves(app)[4].captions).toEqual(initial.captions);
  await select();
  expect(app.shows("Source range: 00:02.00 – 00:03.50")).toBe(true);
  await app.press("redo"); await app.wait(1400);
  expect(saves(app).length).toBe(6);
  expect(saves(app)[5]).toEqual(saved);
  expect(app.value(input)).toBe("");
});

test("Redo removes the footage but not the draft; Undo restores Update on the same range",async()=>{
  const {app,select,checkWrites}=await editor(96,2);
  await select(); await app.press("cut"); await app.wait(1400);
  await app.press("undo"); await app.wait(1400);
  await select(); await app.clear(input); await app.type(input,typed);
  await app.press("redo"); await app.wait(1400);
  expect(app.shows("Source range: 00:02.00 – 00:03.50")).toBe(true);
  expect(app.value(input)).toBe(typed);
  expect(notice(app,"Select a video range, then use Text → Update cue.")).toBe(true);
  expect(app.enabled("save-caption")).toBe(false);
  await app.press("undo"); await app.wait(1400);
  expect(app.value(input)).toBe(typed);
  expect(app.enabled("save-caption")).toBe(true);
  expect(app.shows("Source range: 00:02.00 – 00:03.50")).toBe(true);
  checkWrites(4);
});

test("Do not attach unsaved text to a changed cue at the same index",async()=>{
  const {app,select,initial}=await editor(96,2);
  await select(); await app.clear(input); await app.type(input,"Updated cue");
  await app.press("save-caption"); await app.wait(1400);
  await app.type(input," plus local edits");
  await app.press("undo"); await app.wait(1400);
  expect(app.value(input)).toBe("");
  expect(app.shows("New cue")).toBe(true);
  expect(saves(app).length).toBe(2);
  expect(saves(app)[1]).toEqual(initial);
});

