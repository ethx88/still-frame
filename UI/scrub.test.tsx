import {expect, open, test, type App} from "nsh/test";
import {bridgePort} from "./connection";

const opts = {platform:"macos" as const, width:1160, height:720, clock:{time:1000}};
const thumb = "role:adjustable[Source playhead]";
const indexed = "./playback-index-fixture.tsx";
async function jump(app:App, time:string) {
  await app.type("timecode",time);
  await app.submit("timecode");
}
async function begin(app:App, duration=48) {
  const knob=app.layout(thumb)!;
  const scale=(app.layout("scrubber")!.width-knob.width)/duration;
  await app.touch([{id:1,actions:[{type:"down",target:thumb}]}]);
  return {
    move:(delta:number)=>app.touch([{id:1,actions:[{type:"move",
      position:{x:knob.width/2+delta*scale,y:knob.height/2}}]}]),
    end:(type:"up"|"cancel"="up")=>app.touch([{id:1,actions:[{type}]}]),
  };
}
function draft(app:App, value:string) {
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.texts()).toContain(value+" / 00:24.00");
}

test("Draft keeps its clock and mode across a cut, both directions and both seek cadences",async()=>{
  const app=await open(indexed,opts);
  await app.press("render-preview");
  for (const reverse of [false,true]) for (const pause of [0,85]) {
    await jump(app,reverse?"0.875":"0"); // source 1.625 or zero
    await app.wait(100);
    const drag=await begin(app);
    await drag.move(reverse?-.5625:.5625);
    const first=reverse?"00:00.56":"00:00.31";
    draft(app,first);
    const before=app.layout(thumb)!.x;
    if (pause) await app.wait(pause);
    // Exactly .75 s source: the end of a kept segment and start of a gap.
    await drag.move(reverse?-.875:.75);
    expect(app.layout(thumb)!.x!==before).toBe(true);
    draft(app,first);
    await drag.move(reverse?-1.0625:1.0625);
    await drag.end();
    draft(app,reverse?"00:00.31":"00:00.56");
    expect(app.enabled("undo")).toBe(false);
  }
});

test("Release or touch cancellation in a removed gap still reveals Source; normal Source scrubs stay there",async()=>{
  const app=await open(indexed,opts);
  await app.press("render-preview");
  for (const ending of ["up","cancel"] as const) {
    await app.press("draft");
    await jump(app,"0");
    const drag=await begin(app);
    await drag.move(.5625);
    await app.wait(85);
    await drag.move(.75);
    if (ending==="cancel") await app.keyboard.press("escape");
    draft(app,"00:00.31");
    await drag.end(ending);
    expect(app.shows("Source · frame guide")).toBe(true);
    expect(app.texts()).toContain("00:00.75 / 00:48.00");
    const source=await begin(app);
    await source.move(.3125);
    await source.end();
    expect(app.texts()).toContain("00:01.06 / 00:48.00");
  }
  await app.press("draft");
  const tail=await begin(app);
  await tail.move(47.75-1.0625); // last kept endpoint is seekable
  await tail.end();
  draft(app,"00:24.00");
  const beyond=await begin(app);
  await beyond.move(1); // past the removed tail, clamp to the source end
  await beyond.end();
  expect(app.texts()).toContain("00:48.00 / 00:48.00");
  expect(app.enabled("undo")).toBe(false);
});

test("An extremely short real gap is skipped in flight but can still be inspected on release",async()=>{
  const app=await open("./editor-fixture.tsx",opts);
  await jump(app,"0.1875"); await app.press("mark-in");
  await jump(app,"0.187500001"); await app.press("mark-out");
  await app.press("cut");
  await app.press("render-preview");
  const drag=await begin(app,12);
  await drag.move(.140625);
  await app.wait(85);
  await drag.move(.1875);
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.texts()).toContain("00:00.14 / 00:12.00");
  await drag.end();
  expect(app.shows("Source · frame guide")).toBe(true);
  expect(app.texts()).toContain("00:00.18 / 00:12.00");
});

// NSH exposes video commands in --trace, not app.audio(). The paired
// tests/check-scrub-seeks.py checks the actual Seek calls inside each marker.
test("scrub release commands on 200 mixed-rate clips",async()=>{
  const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
  const segments=Array.from({length:200},(_,i)=>({start:i/8,end:i/8+1/16,rate:i%2 ? .5 : 2}));
  const project={duration:32,screen:"screen.mov",segments,style:{aspect:"source"},zooms:[],captions:[]};
  const status={phase:"editing",project,projectId:"test",sourceUrl:origin+"/media/source/test.mov",export:{state:"idle"}};
  let generation=0;
  const app=await open("./main.tsx",{...opts,width:1000,height:660,network:{
    [api+"status"]:()=>({body:{...status,preview:generation ?
      {state:"done",url:origin+"/media/preview/v"+generation+".mp4"} : {state:"idle"}}}),
    ["POST "+api+"preview"]:()=>{generation++;return {body:{...status,preview:{state:"running"}}};}
  }});
  await app.waitFor("editor");
  async function refresh() {
    await app.press("render-preview");
    await app.waitFor("Edited preview ready.");
    expect(app.shows("Rendered draft")).toBe(true);
  }
  await refresh();

  async function check(mode:"draft"|"source", moves:(number|"hold")[], expected:number[],
      action:"none"|"cancel"|"source"|"draft"|"play"|"refresh"|"speed-2"="none", finalMode=mode) {
    await app.press(mode);
    await jump(app,"0");
    await app.wait(100);
    const drag=await begin(app,32);
    console.log("SCRUB-BEGIN",JSON.stringify(expected));
    for(const move of moves) {
      if(move==="hold") await app.wait(100); else await drag.move(move);
    }
    if(action==="refresh") await refresh();
    else if(action!=="none" && action!=="cancel") await app.press(action);
    await drag.end(action==="cancel"?"cancel":"up");
    console.log("SCRUB-END");
    const time=Math.floor(expected[expected.length-1]*100);
    const value="00:0"+Math.floor(time/100)+"."+String(time%100).padStart(2,"0");
    expect(app.texts()).toContain(value+(finalMode==="draft" ? " / 00:15.62" : " / 00:32.00"));
    expect(app.shows("Play")).toBe(true);
  }

  await check("source",[.5],[.5]);
  await check("draft",[.5,"hold"],[.3125]);
  await check("draft",[.5,"hold",1,"hold",1.5],[.3125,.625,.9375]);
  await check("draft",[.5],[.3125],"cancel");
  // A skipped move needs a release command, even if it returned to .5.
  await check("source",[.5,1,1.5],[.5,1.5]);
  await check("draft",[1.5,1,.5],[.9375,.3125],"cancel");
  await check("source",[.5,1,.5],[.5,.5]);
  await check("draft",[.5,.5625],[.3125,.5625],"none","source");
  await check("draft",[.5,.5625],[.3125,.5625],"cancel","source");
  await check("draft",[.5],[.3125,.5],"source","source");
  await check("source",[.5],[.5,.3125],"draft","draft");
  await check("draft",[.5],[.3125,.3125],"refresh");
  await check("source",[.5],[.5,.5],"play");
  expect(generation).toBe(2);
  expect(app.enabled("undo")).toBe(false);
  expect(app.requests().some(r=>r.url===api+"project")).toBe(false);
  await check("source",[.5],[.5,.5],"speed-2");
  expect(app.enabled("undo")).toBe(true);
});
