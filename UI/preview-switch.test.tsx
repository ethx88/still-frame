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
  await app.press("render-preview"); await app.waitFor("Rendering preview…");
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
  await app.waitFor("Rendering preview…");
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
    await app.waitFor("Rendering preview…");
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
  await app.press("render-preview"); await app.waitFor("Rendering preview…");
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
  await app.waitFor("Rendering preview…");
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
    await app.waitFor("Rendering preview…");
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
  await app.keyboard.press("enter"); await app.waitFor("Rendering preview…");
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
  await app.press("render-preview"); await app.waitFor("Rendering preview…");
  await app.keyboard.press("right"); await settle(done(2)); await app.keyboard.press("right");
  expect(app.shows("00:10.12 / 00:24.00")).toBe(true);
});

test("macos fixture: two Tabs after refresh reach Prev cut from the player",async()=>{
  const {app,settle}=await loaded();
  await app.press("draft"); await tabToPreview(app,"10.125");
  await app.keyboard.press("enter"); await app.waitFor("Rendering preview…");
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
    await app.waitFor("Rendering preview…");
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


// A speed edit can legitimately make the Source and completed Draft clocks
// different. Keep an accepted Source Go local to this pending Motion Draft.
for (const intent of ["go","gap","invalid","none","source","draft30"] as const) {
  test("First Draft readiness respects only matching explicit Source intent: "+intent,async()=>{
    const end=intent==="gap" ? 1.75 : 2;
    const project={...source.project,duration:4,segments:[{start:0,end,rate:1},{start:2,end:4,rate:.5}]};
    const title={...source,project,previewProfiles:true,motionEpoch:"0".repeat(32)};
    let run:{state:string;progress?:number;message?:string;profile?:string;attempt?:string;rev?:string;url?:string}={state:"idle"};
    const app=await open("./main.tsx",{platform:"linux",width:1160,height:720,clock:{},network:{
      [api+"status"]:()=>({body:{...title,preview:run}}),
      ["POST "+api+"preview"]:req=>{
        const body=JSON.parse(req.body || "{}");
        expect(body.profile).toBe(intent==="draft30" ? undefined : "motion60");
        run={state:"running",progress:0,profile:body.profile,attempt:body.requestId};
        return {body:{...title,preview:run}};
      },
    }});
    const go=async(t:string)=>{ await app.type("timecode",t); await app.submit("timecode"); };
    await app.waitFor("editor");
    await go("0.900");
    if(intent==="draft30") await app.press("render-preview");
    else {
      await app.press("tab-Motion");
      await app.press("render-motion-draft");
    }
    await app.waitFor("Rendering preview…");
    expect(app.enabled("draft")).toBe(false);
    if(intent==="source") await app.press("source");
    if(intent==="go" || intent==="gap" || intent==="draft30") {
      await go("1.100");
      await go(intent==="gap" ? "1.875" : "2.000");
    } else if(intent==="invalid") {
      await go("4.500");
      expect(app.value("timecode")).toBe("4.500");
    }
    run={...run,state:"done",rev:"3",url:origin+"/media/preview/sample.mp4?rev=3"};
    await app.waitFor(intent==="draft30" ? "Edited preview ready." : "Motion Draft ready · 60 fps.");
    expect(app.enabled("draft")).toBe(true);
    if(intent==="go" || intent==="gap" || intent==="source") {
      expect(app.shows("Source · frame guide")).toBe(true);
      expect(app.shows((intent==="go" ? "00:02.00" : intent==="gap" ? "00:01.87" : "00:00.90")+" / 00:04.00")).toBe(true);
      expect(app.shows("Play")).toBe(true);
      await app.press("draft");
      expect(app.shows((intent==="go" ? "00:02.00 / 00:06.00" : intent==="gap" ? "00:01.75 / 00:05.75" : "00:00.90 / 00:06.00"))).toBe(true);
    } else {
      expect(app.shows("Rendered draft")).toBe(true);
      expect(app.shows("00:00.00 / 00:06.00")).toBe(true);
    }
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview"]);
  });
}

test("A Draft starts with an ellipsis, keeps real percentages, and can retry after failure",async()=>{
  let preview:{state:string;progress?:number;message?:string;url?:string}={state:"idle"};
  let posts=0;
  const app=await open("./main.tsx",{platform:"linux",width:1160,height:740,clock:{},network:{
    [api+"status"]:()=>({body:{...source,preview}}),
    ["POST "+api+"preview"]:()=>{
      posts++;
      return {body:{...source,preview:preview={state:"running",progress:0}}};
    },
  }});
  await app.waitFor("editor");
  await app.press("render-preview");
  await app.waitFor("Rendering preview…");
  expect(app.shows("Rendering preview  0%")).toBe(false);
  preview={state:"running",progress:.42};
  await app.waitFor("Rendering preview  42%");
  preview={state:"error",message:"Synthetic preview failed"};
  await app.waitFor("Synthetic preview failed");
  expect(app.shows("Rendering preview…")).toBe(false);
  expect(app.enabled("draft")).toBe(false);
  await app.press("render-preview");
  await app.waitFor("Rendering preview…");
  preview=done(7);
  await app.waitFor("Edited preview ready.");
  expect(app.enabled("draft")).toBe(true);
  expect(posts).toBe(2);
});

test("An MP4 already running still shows its real zero percent",async()=>{
  const app=await open("./main.tsx",{platform:"linux",width:1160,height:740,clock:{},network:{
    [api+"status"]:()=>({body:{...source,preview:{state:"idle"},export:{state:"running",progress:0}}}),
  }});
  await app.waitFor("Exporting  0%");
});

for(const terminal of ["error","idle"] as const) {
  for(const watching of ["draft","source","paused"] as const)
    test("Retired draft pauses only the displayed Draft: "+terminal+" / "+watching,async()=>{
      const {app,settle}=await loaded();
      await app.press("draft");
      await app.press("render-preview");
      await app.waitFor("Rendering preview…");
      if(watching==="source") await app.press("source");
      if(watching!=="paused") {
        await app.press("play");
        expect(app.shows("Pause")).toBe(true);
      }
      await settle({state:terminal,message:"Encoder stopped"});
      expect(app.enabled("draft")).toBe(false);
      expect(app.shows("Source · frame guide")).toBe(true);
      expect(app.shows("00:20.62 / 00:48.00")).toBe(true);
      expect(app.shows(watching==="source"?"Pause":"Play")).toBe(true);
      if(watching!=="source") {
        await app.press("play");
        expect(app.shows("Pause")).toBe(true);
        await app.press("play");
      }
      await app.press("render-preview");
      await app.waitFor("Rendering preview…");
      await settle(done(3));
      expect(app.enabled("draft")).toBe(true);
      expect(app.shows("Rendered draft")).toBe(true);
      expect(app.shows("Play")).toBe(true);
      expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview",api+"preview"]);
    });
}

for(const intent of ["go","passive","invalid","source"] as const)
  test("Return from a confirmed Motion Draft respects explicit Source Go: "+intent,async()=>{
    const project={...source.project,duration:4,segments:[{start:0,end:1,rate:1},{start:2,end:4,rate:.5}]};
    const state={...source,project,previewProfiles:true,motionEpoch:"a".repeat(32)};
    let run:{state:string;profile?:string;attempt?:string;rev?:string;url?:string;progress?:number}={state:"idle"};
    const profiles:string[]=[];
    const app=await open("./main.tsx",{platform:"linux",width:1160,height:720,clock:{},network:{
      [api+"status"]:()=>({body:{...state,preview:run}}),
      ["POST "+api+"preview"]:req=>{
        const body=JSON.parse(req.body || "{}");
        profiles.push(body.profile);
        expect(body.profile).toBe(profiles.length===1?"motion60":"draft30");
        run={state:"running",profile:body.profile,attempt:body.requestId,progress:0};
        return {body:{...state,preview:run}};
      },
    }});
    const go=async(t:string)=>{await app.type("timecode",t);await app.submit("timecode");};
    const complete=(rev:number)=>{run={...run,...done(rev),rev:String(rev)};};
    await app.waitFor("editor");await app.press("tab-Motion");
    await app.press("render-motion-draft");await app.waitFor("Rendering preview…");
    complete(1);await app.waitFor("Motion Draft ready · 60 fps.");
    await app.press("source");await go("0.5");
    await app.press("render-preview");await app.waitFor("Rendering preview…");
    expect(app.enabled("draft")).toBe(false);
    if(intent==="go"){await go("1.25");await go("2.5");}
    else if(intent==="invalid"){await go("4.5");expect(app.value("timecode")).toBe("4.5");}
    else if(intent==="source"){await app.press("source");await go("2.5");}
    complete(2);await app.waitFor("Edited preview ready.");
    expect(app.enabled("draft")).toBe(true);
    if(intent==="go" || intent==="source"){
      expect(app.shows("Source · frame guide")).toBe(true);
      expect(app.shows("00:02.50 / 00:04.00")).toBe(true);
      await app.press("draft");expect(app.shows("00:02.00 / 00:05.00")).toBe(true);
    }else{
      expect(app.shows("Rendered draft")).toBe(true);
      expect(app.shows("00:00.00 / 00:05.00")).toBe(true);
    }
    expect(app.shows("Play")).toBe(true);
    expect(profiles).toEqual(["motion60","draft30"]);
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview"]);
  });
