import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";
import type {Segment} from "../Core/timeline.mjs";

const origin="http://127.0.0.1:"+bridgePort;
const api=origin+"/api/";
async function editor(duration:number,segments:Segment[],platform:"linux"|"macos"="macos") {
  const source={phase:"editing",projectId:"sample",project:{screen:"screen.mov",duration,segments,
    style:{},captions:[],zooms:[]},sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  let preview=false;
  const app=await open("./main.tsx",{platform,width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:{...source,preview:preview?
      {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}}}),
    ["POST "+api+"preview"]:()=>{preview=true;return {body:{...source,preview:{state:"running"}}};}
  }});
  await app.waitFor("editor");
  return app;
}
async function jump(app:App,time:number) {
  await app.type("timecode",String(time)); await app.submit("timecode");
}
function at(app:App,clock:string,draft:boolean) {
  expect(app.shows(clock)).toBe(true);
  expect(app.shows(draft?"Rendered draft":"Source · frame guide")).toBe(true);
  expect(app.enabled("split")).toBe(false);
}

test("Prev/next choose strict retained starts across touching clips, gaps and trim, never a deleted end",async()=>{
  const app=await editor(2,[
    {start:.125,end:.375,rate:2},{start:.375,end:.625,rate:.5},
    {start:1,end:1.25,rate:1},{start:1.250000001,end:1.500000001,rate:4}
  ]);
  const before=app.requests().length;
  expect(app.enabled("prev-cut")).toBe(false);
  for (const t of ["00:00.12","00:00.37","00:01.00","00:01.25"]) {
    await app.press("next-cut"); at(app,t+" / 00:02.00",false);
  }
  expect(app.enabled("next-cut")).toBe(false);
  await jump(app,1.25); // The exact left edge of a one-nanosecond deletion.
  expect(app.enabled("next-cut")).toBe(true);
  await app.press("next-cut");
  expect(app.enabled("next-cut")).toBe(false);
  await jump(app,2);
  for (const t of ["00:01.25","00:01.00","00:00.37","00:00.12"]) {
    await app.press("prev-cut"); at(app,t+" / 00:02.00",false);
  }
  expect(app.enabled("prev-cut")).toBe(false);
  expect(app.requests().length).toBe(before);
  await app.press("render-preview"); await app.waitFor("Rendered draft");
  const ready=app.requests().length;
  at(app,"00:00.00 / 00:00.93",true);
  for (const t of ["00:00.12","00:00.62","00:00.87"]) {
    await app.press("next-cut"); at(app,t+" / 00:00.93",true);
  }
  expect(app.enabled("next-cut")).toBe(false);
  for (const t of ["00:00.62","00:00.12","00:00.00"]) {
    await app.press("prev-cut"); at(app,t+" / 00:00.93",true);
  }
  expect(app.enabled("prev-cut")).toBe(false);
  expect(app.enabled("undo")).toBe(false);
  expect(app.requests().length).toBe(ready);
});

test("96 mixed-rate clips: exact seam vs either side, narrow transport, range and draft preserved",async()=>{
  const app=await editor(48,Array.from({length:96},(_,i)=>({
    start:i*.5,end:i*.5+.25,rate:[.5,1,2,4][i%4]
  })));
  for (const id of ["prev-cut","back","play","forward","next-cut","mute-player"])
    expect(app.layout(id)?.clipped).toBe(false);
  await jump(app,2); await app.press("mark-in"); await jump(app,26); await app.press("mark-out");
  for (const draft of [false,true]) {
    if(draft) { await app.press("render-preview"); await app.waitFor("Rendered draft"); }
    const ready=app.requests().length;
    const center=draft?11.25:24;
    const stamps=draft?["00:11.18","00:11.25","00:11.75"]:["00:23.50","00:24.00","00:24.50"];
    const duration=draft?"00:22.50":"00:48.00";
    for (const [offset,button,index] of [
      [-1/32,"next-cut",1],[0,"next-cut",2],[1/32,"prev-cut",1],[0,"prev-cut",0]
    ] as const) {
      await jump(app,center+offset);
      await app.press(button);
      at(app,stamps[index]+" / "+duration,draft);
    }
    await jump(app,draft?22.5:48);
    expect(app.enabled("next-cut")).toBe(false);
    await app.press("prev-cut");
    at(app,(draft?"00:22.43":"00:47.50")+" / "+duration,draft);
    expect(app.enabled("next-cut")).toBe(false);
    expect(app.shows("00:02.00 – 00:26.00")).toBe(true);
    expect(app.enabled("undo")).toBe(false);
    expect(app.enabled("save")).toBe(false);
    expect(app.requests().length).toBe(ready);
  }
});

test("A lone clip has no cut controls until split; undo and redo change available starts",async()=>{
  const app=await editor(12,[{start:1,end:11,rate:1}]);
  for(const t of [0,12,5]) {
    await jump(app,t);
    expect(app.enabled("prev-cut")).toBe(false);
    expect(app.enabled("next-cut")).toBe(false);
  }
  await app.press("split");
  await app.press("prev-cut"); at(app,"00:01.00 / 00:12.00",false);
  await app.press("undo");
  expect(app.enabled("next-cut")).toBe(false);
  await app.press("redo");
  await app.press("next-cut"); at(app,"00:05.00 / 00:12.00",false);
  await app.press("forward"); expect(app.shows("00:06.00 / 00:12.00")).toBe(true);
  await app.press("back"); at(app,"00:05.00 / 00:12.00",false);
});

test("200 clips: thin Video hits keep their source spans and half-open gaps through resize",async()=>{
  const segments=[{start:1,end:1.25,rate:.5},...Array.from({length:199},(_,i)=>({
    start:2+i/8,end:2+i/8+1/16,rate:2,
  }))];
  const app=await editor(27,segments);
  const before=app.requests().length;
  // This headless test checks hit geometry, not rendered pixels.
  for(const width of [1000,1244,1676,1920,1000]){
    await app.setViewport(width,660);
    const lane=app.layout("clips")!;
    const hit=(t:number)=>app.press("clips",{position:{x:Math.round(lane.width*t/27),y:12}});
    await hit(2.03125);
    expect(app.shows("00:02.00 – 00:02.06")).toBe(true);
    expect(app.enabled("split")).toBe(true);
    await hit(2.09375);
    expect(app.shows("00:02.00 – 00:02.06")).toBe(true);
    expect(app.enabled("split")).toBe(false);
    await hit(26.78125);
    expect(app.shows("00:26.75 – 00:26.81")).toBe(true);
    if(width===1244){
      // Two pixels per 1/16 s: an exact end must not select the preceding clip.
      expect(lane.width).toBe(864);
      await hit(2.0625);
      expect(app.shows("00:26.75 – 00:26.81")).toBe(true);
      await hit(2.125);
      expect(app.shows("00:02.12 – 00:02.18")).toBe(true);
      expect(app.enabled("split")).toBe(false);
    }
  }
  expect(app.enabled("undo")).toBe(false);
  expect(app.requests().length).toBe(before);
});

// Linux dispatches raw arrow keys in NSH tests. Check Tab separately on the macOS fixture.
for(const draft of [false,true]) {
  test("Keyboard cut boundaries and Go return to the player in "+(draft?"Draft":"Source"),async()=>{
    const count=draft?512:96;
    const app=await editor(count*.5,Array.from({length:count},(_,i)=>({
      start:i*.5,end:i*.5+.25,rate:[.5,1,2,4][i%4]
    })),"linux");
    await jump(app,2); await app.press("mark-in"); await jump(app,26); await app.press("mark-out");
    if(draft){ await app.press("render-preview"); await app.waitFor("Rendered draft"); }
    const ready=app.requests().length;
    const suffix=draft?" / 02:00.00":" / 00:48.00";
    const key=(name:string)=>app.keyboard.press(name);
    const tabs=async(time:number,n:number)=>{
      await jump(app,time); await app.clear("timecode");
      for(let i=0;i<n;i++) await key("tab");
    };
    // The first press must leave focus on the still-enabled button.
    await tabs(draft ? .75 : 1,4); // preview, stage, canvas, Prev cut
    await key("enter"); await key("enter");
    at(app,"00:00.00"+suffix,draft);
    expect(app.enabled("prev-cut")).toBe(false);
    await key("tab"); await key("shift+tab"); await key("right");
    expect(app.shows("00:00.03"+suffix)).toBe(true);

    await tabs(draft?119.5625:46.5,8); // ... back, play, forward, Next cut
    await key("space"); await key("space");
    at(app,(draft?"01:59.93":"00:47.50")+suffix,draft);
    expect(app.enabled("next-cut")).toBe(false);
    await key("left");
    expect(app.shows((draft?"01:59.90":"00:47.46")+suffix)).toBe(true);

    await app.type("timecode","2"); await key("tab"); await key("enter"); // Go
    expect(app.enabled("jump")).toBe(false);
    await key("right");
    expect(app.shows("00:02.03"+suffix)).toBe(true);
    expect(app.shows("00:02.00 – 00:26.00")).toBe(true);
    expect(app.shows("Play")).toBe(true);
    expect(app.requests().length).toBe(ready);
  });
}

test("Pointer cut and Go, text submit and invalid time do not hand off keyboard controls",async()=>{
  const app=await editor(4,[{start:0,end:1,rate:1},{start:2,end:3,rate:1}],"linux");
  const before=app.requests().length;
  const press=(key:string)=>app.keyboard.press(key);
  await jump(app,1); await press("right");
  expect(app.shows("00:01.00 / 00:04.00")).toBe(true);
  await app.press("prev-cut"); await press("right"); at(app,"00:00.00 / 00:04.00",false);
  await app.press("next-cut"); await press("left"); at(app,"00:02.00 / 00:04.00",false);
  await app.type("timecode","3"); await app.press("jump"); await press("right");
  expect(app.shows("00:03.00 / 00:04.00")).toBe(true);
  await app.type("timecode","8"); await press("tab"); await press("enter"); await press("left");
  expect(app.enabled("jump")).toBe(true);
  expect(app.value("timecode")).toBe("8");
  expect(app.shows("00:03.00 / 00:04.00")).toBe(true);
  expect(app.requests().length).toBe(before);
});

test("macOS fixture: Tab from the player after reaching the last cut",async()=>{
  const app=await editor(4,[{start:0,end:1,rate:1},{start:2,end:3,rate:1}]);
  await jump(app,.5); await app.clear("timecode");
  for(let i=0;i<8;i++) await app.keyboard.press("tab");
  await app.keyboard.press("enter"); at(app,"00:02.00 / 00:04.00",false);
  await app.keyboard.press("tab"); await app.keyboard.press("tab"); // canvas, Prev cut
  await app.keyboard.press("enter"); at(app,"00:00.00 / 00:04.00",false);
});

const decimalCuts=[
  {start:.4,end:1.2,rate:1},{start:2,end:2.6,rate:1},{start:3.2,end:3.8,rate:1}
];
const timeError="Enter seconds or hh:mm:ss.sss within the current video.";
for(const key of ["enter","space","field"]) {
  test("Draft endpoint: decimal cut sum and "+key,async()=>{
    const app=await editor(5,decimalCuts,"linux");
    await app.press("render-preview"); await app.waitFor("Rendered draft");
    const ready=app.requests().length;
    await jump(app,1.99);
    expect(app.shows("00:01.99 / 00:02.00")).toBe(true);
    await app.type("timecode",key==="field"?"00:02.00":key==="space"?"2,000":"2.00");
    if(key==="field") await app.submit("timecode");
    else { await app.keyboard.press("tab"); await app.keyboard.press(key); }
    expect(app.value("timecode")).toBe("");
    expect(app.shows(timeError)).toBe(false);
    at(app,"00:02.00 / 00:02.00",true);
    await app.press("source"); at(app,"00:03.80 / 00:05.00",false);
    await app.press("draft"); at(app,"00:02.00 / 00:02.00",true);
    expect(app.shows("00:00.00 – 00:05.00")).toBe(true);
    expect(app.requests().length).toBe(ready);
  });
}

test("Draft endpoint: zero, removed gap, deliberate 1 ns inset and overrun",async()=>{
  const app=await editor(5,decimalCuts);
  await app.press("render-preview"); await app.waitFor("Rendered draft");
  const ready=app.requests().length;
  await jump(app,0); await app.press("source"); at(app,"00:00.40 / 00:05.00",false);
  await jump(app,1.5); await app.press("draft"); at(app,"00:00.80 / 00:02.00",true);
  await app.press("source"); at(app,"00:02.00 / 00:05.00",false);
  await app.press("draft"); await jump(app,1.999999999);
  expect(app.enabled("split")).toBe(true);
  await jump(app,2.000000001);
  expect(app.value("timecode")).toBe("2.000000001");
  expect(app.shows(timeError)).toBe(true);
  expect(app.enabled("split")).toBe(true);
  expect(app.requests().length).toBe(ready);
});

test("Draft endpoint: indexed mixed rates, not just a three-cut timeline",async()=>{
  // A dyadic 1/16 s prefix also exercises the indexed playback map.
  const prefix=Array.from({length:64},(_,i)=>{
    const start=i/256,rate=i%2?2:.5;
    return {start,end:start+rate/1024,rate};
  });
  const app=await editor(5,[...prefix,...decimalCuts]);
  await app.press("render-preview"); await app.waitFor("Rendered draft");
  await jump(app,2.0625);
  expect(app.value("timecode")).toBe("");
  at(app,"00:02.06 / 00:02.06",true);
  await app.press("source"); at(app,"00:03.80 / 00:05.00",false);
});

test("Draft endpoint: Source remains strict even a few ULPs over its stored length",async()=>{
  const length=2-2*Number.EPSILON;
  const app=await editor(length,[{start:0,end:length,rate:1}]);
  const ready=app.requests().length;
  await jump(app,2);
  expect(app.shows(timeError)).toBe(true);
  expect(app.value("timecode")).toBe("2");
  at(app,"00:00.00 / 00:02.00",false);
  expect(app.requests().length).toBe(ready);
});

for (const draft of [false,true]) {
  test("Time warning: correct a rejected "+(draft?"Draft":"Source")+" jump without moving controls",async()=>{
    const app=await editor(5,decimalCuts,"linux");
    if (draft) { await app.press("render-preview"); await app.waitFor("Rendered draft"); }
    const ready=app.requests().length;
    const controls=()=>["timecode","jump","undo","stage"].map(id=>app.layout(id));
    const initial=controls();
    await app.type("timecode","6"); await app.press("jump");
    expect(app.shows(timeError)).toBe(true);
    expect(controls()).toEqual(initial);
    expect(app.value("timecode")).toBe("6");
    await app.clear("timecode");
    expect(app.shows(timeError)).toBe(false);
    await app.type("timecode","0:60"); await app.submit("timecode");
    expect(app.shows(timeError)).toBe(true);
    expect(app.layout("time-warning")?.clipped).toBe(false);
    await app.clear("timecode"); await app.type("timecode",draft?"00:02.00":"3.8");
    await app.keyboard.press("tab"); await app.keyboard.press("enter");
    expect(app.shows(timeError)).toBe(false);
    expect(app.value("timecode")).toBe("");
    expect(controls()).toEqual(initial);
    at(app,draft?"00:02.00 / 00:02.00":"00:03.80 / 00:05.00",draft);
    expect(app.shows("00:00.00 – 00:05.00")).toBe(true);
    expect(app.requests().length).toBe(ready);
  });
}

for (const receipt of [false,true]) {
  test("Time warning: preserve "+(receipt?"an export receipt":"a delayed preview error"),async()=>{
    const message="Cannot build the edited preview. Check that there is enough space to save the temporary movie before retrying.";
    let first=true;
    const slot="2".repeat(32);
    let receiptParts:{requestId:string;requestSlot:string}|undefined;
    const s={phase:"editing",projectId:"sample",project:{screen:"screen.mov",duration:5,
      segments:decimalCuts,style:{},captions:[],zooms:[]},sourceUrl:origin+"/media/source/sample.mov",exportSlot:slot};
    const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
      [api+"status"]:()=>{
        const busy=first; first=false;
        return {body:{...s,preview:receipt?{state:"idle"}:busy?{state:"running"}:{state:"error",message},
          export:receiptParts?{...receiptParts,state:"done",path:"Demo.mp4"}:{state:"idle"}}};
      },
      ["POST "+api+"export"]:req=>{
        const {requestId,exportSlot}=JSON.parse(req.body!);
        receiptParts={requestId,requestSlot:exportSlot};
        return {body:{...s,preview:{state:"idle"},export:{...receiptParts,state:"running"}}};
      }
    }});
    await app.waitFor("editor");
    if(receipt) await app.press("export-mp4");
    await jump(app,9);
    const action=receipt?"Copy path":"Details";
    await app.waitFor(action);
    const ready=app.requests().length;
    for (const value of [1,9,2]) {
      await app.clear("timecode"); await jump(app,value);
      expect(app.shows(timeError)).toBe(value===9);
      expect(app.shows(action)).toBe(true);
      expect(app.shows(receipt?"Saved   Demo.mp4":message)).toBe(true);
    }
    expect(app.requests().length).toBe(ready);
  });
}

test("Time warning: a Draft overrun may be a valid Source position",async()=>{
  const app=await editor(5,decimalCuts);
  await app.press("render-preview"); await app.waitFor("Rendered draft");
  const ready=app.requests().length;
  await jump(app,3);
  expect(app.shows(timeError)).toBe(true);
  await app.press("source");
  expect(app.value("timecode")).toBe("3");
  expect(app.shows(timeError)).toBe(false);
  await app.press("jump");
  expect(app.shows("00:03.00 / 00:05.00")).toBe(true);
  await app.press("draft");
  expect(app.shows(timeError)).toBe(false);
  expect(app.requests().length).toBe(ready);
});

test("Time warning: correcting the clock cannot clear a failed save",async()=>{
  const message="Not enough space to save this project.";
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:{body:{phase:"editing",projectId:"sample",project:{screen:"screen.mov",duration:5,
      segments:decimalCuts,style:{},captions:[],zooms:[]},sourceUrl:origin+"/media/source/sample.mov",
      preview:{state:"idle"},export:{state:"idle"}}},
    ["POST "+api+"project"]:{status:507,body:{error:message}}
  }});
  await app.waitFor("editor");
  await app.press("id:aspect-4:5"); await app.waitFor(message);
  const ready=app.requests().length;
  expect(app.requests().filter(r=>r.method==="POST").length).toBe(1);
  await jump(app,6);
  expect(app.shows(timeError)).toBe(true);
  expect(app.shows(message)).toBe(true);
  await app.clear("timecode"); await jump(app,2);
  expect(app.shows(timeError)).toBe(false);
  expect(app.shows(message)).toBe(true);
  expect(app.enabled("save")).toBe(true);
  expect(app.requests().length).toBe(ready);
});

