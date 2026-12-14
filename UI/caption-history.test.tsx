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

for(const count of [2,1000]) for(const step of ["undo","redo"]) {
  test("Stay, dismiss or discard pending text before "+step+" across "+count+" cues",async()=>{
    const {app,select,jump,initial}=await editor(96,count);
    await select(); await app.clear(input); await app.type(input,"Updated cue");
    await app.press("save-caption"); await app.wait(1400);
    const updated=saves(app)[0], back=step==="undo";
    if(!back) { await app.press("undo"); await app.wait(1400); await select(); }
    if(count===1000 && back) await app.press("new-caption");
    await app.clear(input);
    if(count!==1000 || back) await app.type(input,typed);
    const value=app.value(input), selection=back && count===1000?"New cue":"2 / "+count;
    const writes=saves(app);
    const unchanged=()=>{
      expect(app.value(input)).toBe(value);
      expect(app.shows(selection)).toBe(true);
      expect(app.shows("Source range: 00:02.25 – 00:03.50")).toBe(true);
      expect(app.enabled("undo")).toBe(back);
      expect(app.enabled("redo")).toBe(!back);
      expect(saves(app)).toEqual(writes);
    };
    await jump("2.25"); await app.press("mark-in");
    const trigger=async()=>{
      if(count===2) await app.press(step);
      else {
        await jump("2.25"); await app.clear("timecode");
        await app.keyboard.press("tab"); await app.keyboard.press("enter");
      }
      await app.wait(1400);
    };
    const label="Discard and "+step;
    await trigger(); // Default cancel
    expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay",label]}]);
    unchanged();
    app.onDialog(()=>null); await trigger(); unchanged();
    app.onDialog(()=>"Stay"); await trigger(); unchanged();
    app.onDialog(()=>label); await trigger();
    expect(app.dialogs().length).toBe(4);
    expect(app.value(input)).toBe("");
    expect(app.shows("New cue")).toBe(true);
    expect(app.enabled(step)).toBe(false);
    expect(saves(app)).toEqual([...writes,back?initial:updated]);
    // No hidden extra history move, even when the user goes back immediately.
    await app.press(back?"redo":"undo"); await app.wait(1400);
    expect(app.dialogs().length).toBe(4);
    expect(saves(app)).toEqual([...writes,back?initial:updated,back?updated:initial]);
  });
}

test("A delayed discard must still match the editor, draft and history step",async()=>{
  const app=await open("./caption-dialog-fixture.tsx",{platform:"linux",width:1000,height:720,clock:{}});
  await app.press("tab-Text"); await app.press("next-caption");
  await app.clear(input); await app.type(input,"Committed"); await app.press("save-caption");
  await app.type(input,typed);
  const check=(count:number)=>expect(app.shows("Asked "+count+"; updates 1; saved Committed")).toBe(true);
  const onPlayer=async()=>{
    await app.type("timecode","1.25"); await app.submit("timecode"); await app.clear("timecode");
    await app.keyboard.press("tab"); await app.keyboard.press("tab");
  };
  await onPlayer();
  await app.keyboard.press("ctrl+z"); await app.keyboard.press("ctrl+z"); await app.press("undo");
  check(1);
  await app.press("toggle-job"); await app.press("toggle-job"); await app.press("accept");
  check(1); // A job started and finished while the prompt was open.
  await app.press("undo"); await app.type(input,"x"); await app.press("accept");
  check(2);
  expect(app.value(input)).toBe("Committed"+typed+"x");
  await app.press("undo"); await app.press("mark-in"); await app.press("accept");
  check(3);
  await app.press("undo"); await app.press("unknown");
  check(4);
  await app.press("undo"); await app.press("external"); await app.press("accept");
  check(5);
  // Undo the unrelated title, then invalidate the caption prompt by leaving.
  await app.press("undo");
  expect(app.value(input)).toBe("Committed"+typed+"x");
  await app.press("undo"); await app.press("leave"); await app.press("accept");
  expect(app.shows("Asked 6; updates 2; saved Committed")).toBe(true);
});

