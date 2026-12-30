// NSH's test driver intercepts all requests. Tests never invoke a recorder.
import { expect, open, test } from "nsh/test";
import { bridgePort, bridgeToken } from "./connection";
const endpoint = "http://127.0.0.1:" + bridgePort + "/api/";
const sample = {
  phase:"editing", projectId:"sample", project:{
    title:"Synthetic composition", duration:12, segments:[{start:0,end:12,rate:1}],
    screen:"screen.mov", events:"events.json", style:{aspect:"16:9"}, zooms:[], captions:[]
  }, exportSlot:"7".repeat(32), export:{state:"idle"}, preview:{state:"idle"}
};
const slot="7".repeat(32), savedSlot="8".repeat(32);
function exportOptions(req:any) {
  const {projectId,requestId,exportSlot,...options}=JSON.parse(req.body!);
  expect(projectId).toBe("sample");
  expect(typeof requestId==="string" && /^[a-f0-9]{32}$/.test(requestId)).toBe(true);
  expect([slot,savedSlot].includes(exportSlot)).toBe(true);
  return options;
}
const sources={
  displays:[{id:8,name:"Studio display",width:1920,height:1080}],
  windows:[{id:5,name:"Calendar",width:600,height:440},{id:6,name:"Maps",width:800,height:500}],
  microphones:[{id:"mic-1",name:"USB microphone"}], cameras:[{id:"cam-1",name:"Studio camera"}]
};
function fixture(opts:{denied?:boolean,previewError?:boolean,unplug?:boolean,previewWait?:"ready"|"unsupported";inventory?:()=>typeof sources}={},platform:"macos"|"linux"="macos") {
  let loads=0;
  let state:any={phase:"idle",export:{state:"idle"},preview:{state:"idle"}};
  function readStatus() {
    if(state.phase==="stopping") state={...sample};
    if(state.preview.state==="running") state={...state,preview:opts.previewError?{state:"error",message:"Invalid movie"}:{state:"done",url:"http://127.0.0.1:7462/media/preview/sample.mp4"}};
    if(state.export.state==="running") state={...state,export:{...state.export,state:"done",path:"/Movies/short.mp4"}};
    return {body:state};
  }
  return open("./main.tsx", {platform,width:1000,height:660,clock:{},network:{
    [endpoint+"status"]:readStatus,
    [endpoint+"status?wait=preview"]:()=>opts.previewWait==="ready"?readStatus():{status:404,body:{error:"Not found."}},
    [endpoint+"sources"]:()=>opts.denied?{status:403,body:{error:"Screen Recording permission required."}}:
      {body:opts.inventory?.() ?? (opts.unplug && loads++ ? {...sources,displays:[{id:9,name:"Replacement",width:1280,height:720}],cameras:[]}:sources)},
    [endpoint+"projects"]:{body:{projects:[{id:"sample",title:"Synthetic composition",duration:12,updatedAt:"2026-12-13T02:03:00Z"}]}},
    ["POST "+endpoint+"demo"]:()=>({body:state={...sample}}),
    ["POST "+endpoint+"open"]:()=>({body:state={...sample}}),
    ["POST "+endpoint+"project"]:req=>({body:state={...state,exportSlot:savedSlot,project:JSON.parse(req.body!).project}}),
    ["POST "+endpoint+"start"]:()=>({body:state={...state,phase:"recording"}}),
    ["POST "+endpoint+"stop"]:()=>({body:state={...state,phase:"stopping"}}),
    ["POST "+endpoint+"preview"]:()=>({body:state={...state,preview:{state:"running"}, ...(opts.previewWait ? {waitPreview:true}: {})}}),
    ["POST "+endpoint+"export"]:req=>{
      const {requestId,exportSlot}=JSON.parse(req.body!);
      return {body:state={...state,export:{state:"running",progress:0.25,requestId,requestSlot:exportSlot}}};
    }
  }});
}

test("capture requires a chosen source and countdown is cancellable",async()=>{
  const app=await fixture();
  await app.waitFor("On this Mac");
  expect(app.enabled("start")).toBe(false);
  expect(app.requests().length).toBe(1);
  await app.press("load-sources");
  await app.waitFor("source-picker");
  expect(app.layout("start")?.clipped).toBe(false);
  await app.press("start");
  await app.press("cancel");
  await app.wait(3200);
  expect(app.requests().some(r=>r.url.endsWith("/start"))).toBe(false);
  expect(app.enabled("start")).toBe(true);
});
test("reselecting Region preserves the crop and its validation until Reset",async()=>{
  const other={id:9,name:"Side panel",width:1280,height:720};
  let displays=sources.displays;
  const app=await fixture({inventory:()=>({...sources,displays})});
  const rect=()=>[0,1,2,3].map(i=>app.value("region-"+i));
  await app.waitFor("On this Mac"); await app.press("load-sources"); await app.waitFor("source-picker");
  await app.press("Source-Region");
  const crop=["17","42","320","240"];
  for(const [i,value] of crop.entries()) {
    await app.clear("region-"+i); await app.type("region-"+i,value);
  }
  await app.press("Source-Region");
  expect(rect()).toEqual(crop);
  expect(app.enabled("start")).toBe(true);
  displays=[other,...sources.displays];
  await app.press("Refresh sources"); await app.waitFor("On this Mac");
  await app.press("Source-Region");
  expect(rect()).toEqual(crop);
  await app.clear("region-2"); await app.press("Source-Region");
  expect(rect()).toEqual(["17","42","","240"]);
  expect(app.enabled("start")).toBe(false);
  await app.press("Reset");
  expect(rect()).toEqual(["240","135","1440","810"]);
  expect(app.enabled("start")).toBe(true);
  await app.press("source-picker"); await app.press("Side panel   ·   1280 × 720");
  expect(rect()).toEqual(["160","90","960","540"]);
  await app.clear("region-0"); await app.press("Source-Display"); await app.press("Source-Region");
  expect(rect()).toEqual(["160","90","960","540"]);
  expect(app.requests().some(r=>r.method==="POST")).toBe(false);
});
test("regions validate, optional audio is opt-in, stop opens the editor",async()=>{
  const app=await fixture();
  await app.waitFor("On this Mac");
  await app.press("load-sources");
  await app.waitFor("source-picker");
  await app.press("Source-Region");
  expect(app.value("region-0")).toBe("240");
  await app.clear("region-2"); await app.type("region-2","2800");
  expect(app.enabled("start")).toBe(false);
  await app.press("Reset");
  await app.press("system-audio"); await app.press("Capture-60 fps");
  await app.press("Countdown-Off"); await app.press("start"); await app.waitFor("Recording");
  const req=app.requests().find(r=>r.url===endpoint+"start")!;
  expect(JSON.parse(req.body!)).toEqual({display:8,region:[240,135,1440,810],systemAudio:true,fps:60});
  expect(Object.values(req.headers).includes(bridgeToken)).toBe(true);
  await app.press("stop"); await app.waitFor("editor");
  expect(app.shows("save")).toBe(true);
});
test("system audio scope follows the selected recording source and opt-in",async()=>{
  let windows=sources.windows;
  const app=await fixture({inventory:()=>({...sources,windows})});
  const hint="system-audio-scope";
  const region="Region crops the picture, not system audio.";
  const window="May include sound from the app’s other windows.";
  await app.waitFor("On this Mac");
  await app.press("Source-Region"); await app.press("system-audio");
  expect(app.shows(hint)).toBe(false);
  await app.press("system-audio"); await app.press("load-sources"); await app.waitFor("source-picker");
  expect(app.shows(hint)).toBe(false);
  await app.press("system-audio");
  expect(app.shows(region)).toBe(true);
  expect(app.shows(window)).toBe(false);
  expect(app.layout(hint)?.clipped).toBe(false);
  await app.press("Source-Window");
  expect(app.shows(window)).toBe(true);
  expect(app.shows(region)).toBe(false);
  expect(app.layout(hint)?.clipped).toBe(false);
  await app.press("system-audio"); expect(app.shows(hint)).toBe(false);
  await app.press("system-audio"); await app.press("Source-Display");
  expect(app.shows(hint)).toBe(false);
  await app.press("Source-Window"); windows=[];
  await app.press("Refresh sources"); await app.waitFor("On this Mac");
  expect(app.shows(hint)).toBe(false);
  expect(app.enabled("start")).toBe(false);
  expect(app.requests().some(r=>r.method==="POST")).toBe(false);
});
test("permission denial never starts a recording",async()=>{
  const app=await fixture({denied:true});
  await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("Screen Recording permission required.");
  expect(app.enabled("start")).toBe(false);
});
test("demo opens without capture permission; edited timeline is saved before export",async()=>{
  const app=await fixture();
  await app.press("demo"); await app.waitFor("editor");
  expect(app.requests().some(r=>r.url===endpoint+"sources")).toBe(false);
  await app.press("speed-2");
  await app.press("export-mp4"); await app.waitFor("Copy path");
  const saves=app.requests().filter(r=>r.method==="POST");
  expect(saves.map(r=>r.url.slice(endpoint.length))).toEqual(["demo","project","export"]);
  expect(JSON.parse(saves[1].body!).project.segments[0].rate).toBe(2);
  expect(JSON.parse(saves[2].body!).exportSlot).toBe(savedSlot);
  expect(exportOptions(saves[2])).toEqual({kind:"mp4",width:1920,height:1080,fps:30});
  await app.press("Copy path"); expect(app.clipboard()).toBe("/Movies/short.mp4");
});
test("open an existing project, surface errors and allow retry",async()=>{
  const app=await fixture({previewError:true});
  await app.press("projects"); await app.waitFor("open-sample");
  await app.press("open-sample"); await app.waitFor("editor");
  await app.press("render-preview"); await app.waitFor("Invalid movie");
  expect(app.enabled("render-preview")).toBe(true);
});
test("window selector and optional devices reach the recorder", async()=>{
  const app=await fixture(); await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("source-picker");
  await app.press("Source-Window"); await app.press("source-picker");
  await app.press("Maps   ·   800 × 500");
  await app.press("microphone"); await app.press("USB microphone");
  await app.press("camera"); await app.press("Studio camera");
  await app.press("start"); await app.wait(3150); await app.waitFor("Recording");
  const req=app.requests().find(r=>r.url===endpoint+"start")!;
  expect(JSON.parse(req.body!)).toEqual({window:6,mic:"mic-1",camera:"cam-1",fps:30,systemAudio:false});
});
test("a drag draws a top-left-relative crop", async()=>{
  const app=await fixture(); await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("source-picker");
  await app.press("Source-Region");
  const {width:w,height:h}=app.layout("coordinate-map")!;
  await app.touch([{id:1,actions:[
    {type:"down",target:"coordinate-map",position:{x:w*.25,y:h*.25}},
    {type:"move",position:{x:w*.75,y:h*.75}}, {type:"up"}
  ]}]);
  expect(app.value("region-0")).toBe("480");
  expect(app.value("region-1")).toBe("270");
  expect(app.value("region-2")).toBe("960");
  expect(app.value("region-3")).toBe("540");
});
test("draft invalidation, title autosave, portrait GIF", async()=>{
  const app=await fixture(); await app.press("demo"); await app.waitFor("editor");
  await app.press("render-preview"); await app.waitFor("Edited preview ready.");
  expect(app.enabled("draft")).toBe(true);
  await app.press("speed-2");
  expect(app.enabled("draft")).toBe(false);
  await app.clear("project-title"); await app.type("project-title","Review");
  await app.wait(1200); await app.waitFor("Project saved.");
  const saved=app.requests().filter(r=>r.url===endpoint+"project");
  expect(JSON.parse(saved[saved.length-1].body!).project.title).toBe("Review");
  await app.press("9:16");
  await app.press("resolution"); await app.press("2160p");
  await app.press("export-gif"); await app.waitFor("Copy path");
  const req=app.requests().find(r=>r.url===endpoint+"export")!;
  expect(exportOptions(req)).toEqual({kind:"gif",width:1080,height:1920,fps:15});
});
test("preview waits for readiness without polling at idle or during manual export", async()=>{
  const app=await fixture({previewWait:"ready"});
  await app.press("demo"); await app.waitFor("editor");
  await app.press("render-preview"); await app.waitFor("Edited preview ready.");
  expect(app.enabled("draft")).toBe(true);
  const waits=()=>app.requests().filter(r=>r.url===endpoint+"status?wait=preview").length;
  const requestCount=app.requests().length;
  expect(waits()).toBe(1);
  await app.wait(1900);
  expect(app.requests().length).toBe(requestCount);
  await app.press("export-mp4"); await app.waitFor("Copy path");
  expect(waits()).toBe(1);
});
test("an unavailable preview wait falls back to ordinary status for the session", async()=>{
  const app=await fixture({previewWait:"unsupported"});
  await app.press("demo"); await app.waitFor("editor");
  for(let i=0;i<2;i++) {
    await app.press("render-preview"); await app.waitFor("Edited preview ready.");
    expect(app.enabled("draft")).toBe(true);
  }
  const waits=app.requests().filter(r=>r.url===endpoint+"status?wait=preview");
  expect(waits.length).toBe(1);
});
test("recording is blocked after a chosen screen or camera vanishes", async()=>{
  const app=await fixture({unplug:true});
  await app.waitFor("On this Mac"); await app.press("Source-Region");
  await app.press("load-sources"); await app.waitFor("source-picker");
  expect(app.value("region-2")).toBe("1440");
  await app.press("camera"); await app.press("Studio camera");
  await app.press("Refresh sources");
  await app.waitFor("The previous source is no longer available. Choose a new one.");
  expect(app.enabled("start")).toBe(false);
  await app.press("source-picker"); await app.press("Replacement   ·   1280 × 720");
  expect(app.value("region-2")).toBe("960");
  expect(app.enabled("start")).toBe(false);
  await app.press("camera"); await app.press("Default camera");
  expect(app.enabled("start")).toBe(true);
  expect(app.requests().some(r=>r.url.endsWith("/start"))).toBe(false);
});
test("MP4 codec and quality reach the bridge, but do not leak into GIF",async()=>{
  const app=await fixture();
  await app.press("demo"); await app.waitFor("editor");
  expect(app.layout("export-codec")?.clipped).toBe(false);
  expect(app.layout("export-quality")?.clipped).toBe(false);
  expect(app.layout("project-title")!.width>80).toBe(true);
  await app.press("export-codec"); await app.press("HEVC");
  await app.press("export-quality"); await app.press("High");
  await app.press("export-fps"); await app.press("60 fps");
  await app.press("export-mp4"); await app.waitFor("render-progress");
  expect(app.enabled("export-mp4")).toBe(false);
  await app.waitFor("Copy path");
  await app.press("export-gif"); await app.waitFor("Copy path");
  const bodies=app.requests().filter(r=>r.url===endpoint+"export").map(exportOptions);
  expect(bodies).toEqual([
    {kind:"mp4",width:1920,height:1080,fps:60,codec:"hevc",quality:"high"},
    {kind:"gif",width:1920,height:1080,fps:15}
  ]);
});
test("MP4 preferences persist across projects and let users return to H.264",async()=>{
  const app=await fixture();
  await app.press("demo"); await app.waitFor("editor");
  await app.press("export-quality"); await app.press("Draft");
  await app.press("export-codec"); await app.press("HEVC");
  await app.press("projects"); await app.waitFor("open-sample");
  await app.press("open-sample"); await app.waitFor("editor");
  expect(app.shows("HEVC")).toBe(true); expect(app.shows("Draft")).toBe(true);
  await app.press("export-codec"); await app.press("H.264");
  await app.press("export-mp4"); await app.waitFor("Copy path");
  const req=app.requests().find(r=>r.url===endpoint+"export")!;
  expect(exportOptions(req)).toEqual({kind:"mp4",width:1920,height:1080,fps:30,quality:"draft"});
});

test("New recording ignores a detached display and starts with optional inputs off",async()=>{
  const app=await fixture({unplug:true});
  await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("source-picker");
  await app.press("Source-Window"); await app.press("source-picker"); await app.press("Maps   ·   800 × 500");
  await app.press("microphone"); await app.press("USB microphone");
  await app.press("camera"); await app.press("Studio camera");
  await app.press("system-audio"); await app.press("Capture-60 fps"); await app.press("Countdown-5 s");
  await app.press("start"); await app.press("cancel"); await app.wait(5200);
  expect(app.shows("Maps   ·   800 × 500")).toBe(true);
  await app.press("demo"); await app.waitFor("editor"); await app.press("New recording");
  await app.waitFor("load-sources");
  expect(app.enabled("start")).toBe(false);
  expect(app.requests().filter(r=>r.url===endpoint+"sources").length).toBe(1);
  await app.press("load-sources"); await app.waitFor("source-picker");
  expect(app.shows("Replacement   ·   1280 × 720")).toBe(true);
  expect(app.enabled("start")).toBe(true);
  expect(app.accessibility("id:Countdown-3 s")?.selected).toBe(true);
  await app.wait(5200);
  expect(app.requests().some(r=>r.url===endpoint+"start")).toBe(false);
  await app.press("start"); await app.wait(3200);
  const starts=app.requests().filter(r=>r.url===endpoint+"start");
  expect(starts.map(r=>JSON.parse(r.body!))).toEqual([{display:9,fps:30,systemAudio:false}]);
});

test("New recording uses fresh display order, but Escape and Refresh keep the current region pin",async()=>{
  const other={id:9,name:"Other",width:1280,height:720};
  let displays=[other,...sources.displays];
  const app=await fixture({inventory:()=>({...sources,displays})});
  await app.waitFor("On this Mac"); await app.press("load-sources"); await app.waitFor("source-picker");
  expect(app.shows("Other   ·   1280 × 720")).toBe(true);
  await app.press("projects"); await app.waitFor("project-search");
  displays=[...sources.displays,other];
  await app.press("New recording"); await app.waitFor("load-sources");
  await app.press("load-sources"); await app.waitFor("source-picker");
  expect(app.shows("Studio display   ·   1920 × 1080")).toBe(true);
  await app.press("Source-Region"); await app.clear("region-0"); await app.type("region-0","17");
  await app.press("start"); await app.wait(2000); await app.keyboard.press("escape");
  await app.waitFor("Countdown cancelled.");
  displays=[other,...sources.displays];
  await app.press("Refresh sources"); await app.waitFor("On this Mac"); await app.wait(3200);
  expect(app.shows("Studio display   ·   1920 × 1080")).toBe(true);
  expect(app.value("region-0")).toBe("17");
  expect(app.enabled("start")).toBe(true);
  expect(app.requests().some(r=>r.url===endpoint+"start")).toBe(false);
});

test("System audio is opt-in and moves the switch on both presses without starting capture",async()=>{
  const app=await fixture();
  await app.waitFor("On this Mac");
  const id="system-audio";
  const check=(on:boolean)=>{
    const control=app.accessibility(id);
    expect(control?.role).toBe("switch");
    expect(control?.name).toBe("System audio");
    expect(control?.checked).toBe(String(on));
    expect(app.layout(id)?.clipped).toBe(false);
  };
  check(false);
  await app.press("load-sources"); await app.waitFor("source-picker");
  check(false);
  for (const on of [true,false]) {
    const before=app.workCounts().layouts;
    await app.press(id); check(on);
    // NSH headless exposes no thumb selector. A color-only change did no
    // layout; changing the track's flex alignment must lay out the thumb.
    expect(app.workCounts().layouts>before).toBe(true);
  }
  expect(app.requests().some(r=>r.method==="POST")).toBe(false);
  await app.press("Countdown-Off"); await app.press("start"); await app.waitFor("Recording");
  const starts=app.requests().filter(r=>r.url===endpoint+"start");
  expect(starts.map(r=>JSON.parse(r.body!))).toEqual([{display:8,fps:30,systemAudio:false}]);
});

test("System audio keeps keyboard activation and never starts a recording on its own",async()=>{
  const app=await fixture();
  await app.waitFor("On this Mac");
  // Tab past Open demo, Projects, the three source choices and Load sources.
  for(let i=0;i<7;i++) await app.keyboard.press("tab");
  await app.keyboard.press("space");
  expect(app.accessibility("system-audio")?.checked).toBe("true");
  await app.keyboard.press("enter");
  expect(app.accessibility("system-audio")?.checked).toBe("false");
  expect(app.requests().some(r=>r.method==="POST")).toBe(false);
});

// All requests, including the final intentionally elapsed countdown, are intercepted.
for(const platform of ["macos","linux"] as const) test("Window Escape scope: "+platform,async()=>{
  const app=await fixture({},platform);
  const starts=()=>app.requests().filter(r=>r.url===endpoint+"start");
  await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("source-picker");
  console.log("ESC-READY",platform);
  for(const seconds of [3,5]) {
    await app.press("Countdown-"+seconds+" s");
    await app.press("start"); await app.waitFor("cancel");
    await app.wait((seconds-1)*1000);
    await app.keyboard.press("escape"); await app.waitFor("Countdown cancelled.");
    await app.wait(1500);
    expect(starts().length).toBe(0);
    expect(app.enabled("start")).toBe(true);
    expect(app.accessibility("id:Countdown-"+seconds+" s")?.selected).toBe(true);
    await app.keyboard.press("escape");
    expect(app.shows("source-picker")).toBe(true);
  }
  await app.press("start"); await app.press("cancel"); await app.wait(5300);
  expect(starts().length).toBe(0);
  await app.press("start"); await app.wait(5300); await app.waitFor("Recording");
  await app.keyboard.press("escape");
  expect(starts().length).toBe(1);
  expect(app.requests().some(r=>r.url===endpoint+"stop")).toBe(false);
  await app.press("stop"); await app.waitFor("editor");
  await app.keyboard.press("mod+o"); await app.waitFor("project-search");
  console.log("ESC-END",platform);
});


test("GIF action format context remains visible through busy and saved receipt",async()=>{
  const app=await fixture({},"linux");
  await app.press("demo"); await app.waitFor("editor");
  const label="GIF · 15 fps · silent", name="Export GIF at 15 fps without audio";
  const labelVisible=()=>{
    expect(app.shows(label)).toBe(true);
    expect(app.accessibility("id:export-gif")?.name).toBe(name);
    expect(app.layout("export-gif")?.clipped).toBe(false);
    expect(app.layout("export-mp4")?.clipped).toBe(false);
    expect(app.layout("export-mp4")!.width>=90).toBe(true);
  };
  labelVisible();
  expect(app.texts().some(t=>t.includes("GIF: 15 fps · silent"))).toBe(true);
  await app.press("export-fps"); await app.press("60 fps");
  await app.press("export-codec"); await app.press("HEVC");
  await app.press("export-quality"); await app.press("High");
  await app.press("export-mp4"); await app.waitFor("render-progress");
  labelVisible(); expect(app.enabled("export-gif")).toBe(false); expect(app.enabled("export-mp4")).toBe(false);
  await app.waitFor("Copy path");
  labelVisible(); expect(app.enabled("export-gif")).toBe(true);
  expect(app.texts().some(t=>t.includes("GIF: 15 fps · silent"))).toBe(false);
  await app.press("export-gif"); await app.waitFor("render-progress");
  labelVisible(); expect(app.enabled("export-gif")).toBe(false);
  await app.waitFor("Copy path"); labelVisible();
  expect(app.requests().filter(r=>r.url===endpoint+"export").map(exportOptions)).toEqual([
    {kind:"mp4",width:1920,height:1080,fps:60,codec:"hevc",quality:"high"},
    {kind:"gif",width:1920,height:1080,fps:15}
  ]);
});
