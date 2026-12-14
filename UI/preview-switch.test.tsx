import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";

const origin="http://127.0.0.1:"+bridgePort;
const api=origin+"/api/";
const done=(rev:number)=>({state:"done",url:origin+"/media/preview/sample.mp4?rev="+rev});
const source={phase:"editing",projectId:"sample",project:{screen:"screen.mov",duration:48,
  segments:Array.from({length:96},(_,i)=>({start:i*.5,end:i*.5+.25,rate:1})),style:{},captions:[],zooms:[]},
  sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};

async function loaded(reply:"delayed"|"rejected"|"lost"|"offline"|"finished"|"stale"="delayed",platform:"macos"|"linux"="macos") {
  let preview:{state:string;url?:string;message?:string;progress?:number}={state:"idle"};
  let count=0;
  const app=await open("./main.tsx",{platform,width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>count===2 && reply==="offline" ? {error:"offline"} : {body:{...source,preview}},
    ["POST "+api+"preview"]:()=>{
      if(++count===2 && reply==="rejected") return {status:507,body:{error:"Disk full"}};
      if(count===2 && reply==="finished") { preview=done(2); return {error:"Reply lost"}; }
      preview={state:"running",progress:0};
      if(count===2 && reply==="stale") return {body:{...source,preview,waitPreview:true,previewTitleStable:true}};
      if(count===2 && (reply==="lost" || reply==="offline")) return {error:"Reply lost"};
      return {body:{...source,preview},delay:count===2?300:0};
    },
    [api+"status?wait=preview"]:()=>({body:{...source,preview},delay:500}),
    ["POST "+api+"project-title"]:()=>{preview=done(2); return {body:{...source,preview}};},
    ["POST "+api+"export"]:()=>({body:{...source,preview,export:{state:"running"}}})
  }});
  await app.waitFor("editor");
  await app.press("render-preview"); await app.waitFor("Rendering preview  0%");
  preview=done(1); await app.waitFor("Rendered draft");
  await app.press("source");
  await app.type("timecode","20.625"); await app.press("jump");
  expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
  return {app,settle:async(job:typeof preview)=>{preview=job; await app.wait(800);}};
}

test("A refresh blocks Draft before and after acceptance; Source playback and its timestamp survive",async()=>{
  const {app,settle}=await loaded();
  await app.press("render-preview");
  expect(app.shows("Updating project…")).toBe(true);
  expect(app.enabled("draft")).toBe(false);
  await app.waitFor("Rendering preview  0%");
  expect(app.enabled("draft")).toBe(false);
  app.onDialog(()=>"Keep working");
  await app.quitRequest(); expect(app.quit()).toBe(false);
  expect(app.enabled("draft")).toBe(false);
  await app.press("source"); await app.press("play");
  await settle(done(2));
  expect(app.shows("Source · frame guide")).toBe(true);
  expect(app.shows("Pause")).toBe(true);
  expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
  expect(app.enabled("draft")).toBe(true);
  await app.press("draft");
  expect(app.shows("00:10.37 / 00:24.00")).toBe(true);
  expect(app.enabled("save")).toBe(false);
  expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview"]);
});

for(const terminal of ["error","idle"]) {
  test("Refresh ending in "+terminal+" cannot reopen the retired draft; retry works",async()=>{
    const {app,settle}=await loaded();
    await app.press("draft"); await app.press("render-preview");
    await app.waitFor("Rendering preview  0%");
    expect(app.shows("Rendered draft")).toBe(true);
    await settle({state:terminal,message:"Encoder stopped"});
    expect(app.enabled("draft")).toBe(false);
    expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
    expect(app.shows("Source · frame guide")).toBe(true);
    if (terminal==="error") expect(app.shows("Encoder stopped")).toBe(true);
    await app.press("render-preview"); await settle(done(3));
    expect(app.shows("Rendered draft")).toBe(true);
    expect(app.enabled("draft")).toBe(true);
  });
}

test("A confirmed preflight rejection keeps the old draft available, including during an export",async()=>{
  const {app}=await loaded("rejected");
  await app.press("render-preview"); await app.waitFor("Disk full");
  expect(app.enabled("draft")).toBe(true);
  await app.press("export-mp4");
  expect(app.enabled("draft")).toBe(true);
  await app.press("draft");
  expect(app.shows("00:10.37 / 00:24.00")).toBe(true);
});

test("Lost POST reply still blocks a draft the bridge has retired",async()=>{
  const {app,settle}=await loaded("lost");
  await app.press("render-preview"); await app.waitFor("Rendering preview  0%");
  expect(app.enabled("draft")).toBe(false);
  expect(app.enabled("source")).toBe(true);
  await app.press("source"); await settle(done(2));
  expect(app.enabled("draft")).toBe(true);
  await app.press("draft");
  expect(app.shows("00:10.37 / 00:24.00")).toBe(true);
});

test("When POST and status both fail, do not guess that the old URL works",async()=>{
  const {app}=await loaded("offline");
  await app.press("render-preview"); await app.wait(50);
  expect(app.enabled("draft")).toBe(false);
  expect(app.enabled("source")).toBe(true);
  expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
});

test("Lost POST reply recovers an already finished new revision, not a false failure",async()=>{
  const {app}=await loaded("finished");
  await app.press("draft"); await app.press("render-preview");
  await app.waitFor("Edited preview ready.");
  expect(app.enabled("draft")).toBe(true);
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.shows("00:10.37 / 00:24.00")).toBe(true);
});

test("Late running response must not replace the draft already confirmed by a title save",async()=>{
  const {app}=await loaded("stale");
  await app.press("draft"); await app.press("render-preview");
  await app.waitFor("Rendering preview  0%");
  expect(app.requests().some(r=>r.url===api+"status?wait=preview")).toBe(true);
  await app.press("play");
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.shows("Pause")).toBe(true);
  await app.type("project-title","R"); await app.press("save");
  await app.waitFor("Edited preview ready.");
  await app.wait(800);
  expect(app.enabled("draft")).toBe(true);
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.shows("00:10.37 / 00:24.00")).toBe(true);
  expect(app.enabled("undo")).toBe(true);
  await app.press("undo");
  expect(app.enabled("draft")).toBe(false);
  expect(app.value("project-title")).toBe("");
});

async function tabToPreview(app:App,time:string) {
  await app.type("timecode",time); await app.submit("timecode"); await app.clear("timecode");
  await app.keyboard.press("tab"); // Go and both history controls are disabled.
}

for (const key of ["enter","space"]) {
  test("Refresh keeps Draft keyboard seeking during and after the job: "+key,async()=>{
    const {app,settle}=await loaded("delayed","linux");
    await app.press("draft"); await tabToPreview(app,"10.125");
    await app.keyboard.press(key);
    expect(app.enabled("render-preview")).toBe(false);
    await app.keyboard.press("right");
    expect(app.shows("00:10.15 / 00:24.00")).toBe(true);
    await app.waitFor("Rendering preview  0%");
    await settle(done(2));
    expect(app.enabled("render-preview")).toBe(true);
    await app.keyboard.press("right");
    expect(app.shows("00:10.19 / 00:24.00")).toBe(true);
    expect(app.shows("Play")).toBe(true);
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview"]);
  });
}

test("A completed refresh does not reclaim focus after typing a new time",async()=>{
  const {app,settle}=await loaded("delayed","linux");
  await tabToPreview(app,"20.625");
  await app.keyboard.press("enter"); await app.waitFor("Rendering preview  0%");
  await app.keyboard.press("right"); expect(app.shows("00:20.65 / 00:48.00")).toBe(true);
  await app.type("timecode","2");
  await settle(done(2)); expect(app.shows("Rendered draft")).toBe(true);
  await app.keyboard.press("tab"); await app.keyboard.press("enter"); // Go
  expect(app.shows("00:02.00 / 00:24.00")).toBe(true);
  expect(app.value("timecode")).toBe("");
});

test("Pointer refresh does not hand keyboard focus to the player",async()=>{
  const {app,settle}=await loaded("delayed","linux");
  await app.press("draft"); await tabToPreview(app,"10.125");
  await app.press("render-preview"); await app.waitFor("Rendering preview  0%");
  await app.keyboard.press("right"); await settle(done(2)); await app.keyboard.press("right");
  expect(app.shows("00:10.12 / 00:24.00")).toBe(true);
});

test("macos fixture: two Tabs after refresh reach Prev cut from the player",async()=>{
  const {app,settle}=await loaded();
  await app.press("draft"); await tabToPreview(app,"10.125");
  await app.keyboard.press("enter"); await app.waitFor("Rendering preview  0%");
  await settle(done(2));
  await app.keyboard.press("tab"); // canvas
  await app.keyboard.press("tab"); await app.keyboard.press("enter"); // Prev cut
  expect(app.shows("00:10.00 / 00:24.00")).toBe(true);
});

for (const success of [true,false]) {
  test("Color filters: unavailable only while preview is pending, then "+(success?"ready":"failed"),async()=>{
    const {app,settle}=await loaded("delayed","linux");
    const filters=(enabled:boolean)=>{
      for (const name of ["none","mono","warm"]) expect(app.enabled("filter-"+name)).toBe(enabled);
      expect(app.accessibility("id:filter-none")?.selected).toBe(true);
      expect(app.enabled("mute-player")).toBe(true);
    };
    await app.scroll("inspector-scroll",400);
    filters(true);
    await app.press("mute-player"); await app.press("render-preview");
    expect(app.shows("Updating project…")).toBe(true);
    filters(false);
    await app.waitFor("Rendering preview  0%");
    filters(false);
    await app.press("source");
    await settle(success?done(2):{state:"error",message:"Preview unavailable"});
    filters(true);
    await app.press("filter-none"); await app.wait(1200);
    expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
    expect(app.shows("Unmute")).toBe(true);
    expect(app.shows("Play")).toBe(true);
    expect(app.enabled("draft")).toBe(success);
    expect(app.enabled("undo")).toBe(false);
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview"]);
  });
}

