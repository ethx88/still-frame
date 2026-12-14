import {expect, open, test} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort;
async function scrub(cuts:number, cues:number) {
  const duration=512, step=duration/cuts;
  const segments=Array.from({length:cuts},(_,i)=>({start:i*step,end:(i+1)*step-.125,rate:i%2?2:1}));
  const captions=Array.from({length:cues},(_,i)=>({start:i*duration/cues,end:(i+1)*duration/cues-.0625,text:"Cue "+i}));
  const project={duration,screen:"screen.mov",segments,zooms:[],style:{aspect:"source"},captions};
  const state={phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/demo.mov",
    export:{state:"idle"},preview:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [origin+"/api/status"]:{body:state,delay:30},
  }});
  await app.waitFor("editor");
  const requests=app.requests().length;
  const thumb="role:adjustable[Source playhead]";
  const knob=app.layout(thumb)!;
  const scale=(app.layout("scrubber")!.width-knob.width)/duration;
  await app.touch([{id:1,actions:[{type:"down",target:thumb}]}]);
  async function move(t:number) {
    await app.wait(100); // One decoder seek per move in both samples.
    const before=app.workCounts().ops;
    await app.touch([{id:1,actions:[{type:"move",
      position:{x:knob.width/2+t*scale,y:knob.height/2}}]}]);
    const ops=app.workCounts().ops-before;
    expect(app.enabled("prev-cut")).toBe(cuts>1 && t>0);
    expect(app.enabled("next-cut")).toBe(cuts>1 && t<segments[cuts-1].start);
    expect(app.enabled("mark-in")).toBe(t<duration);
    expect(app.enabled("mark-out")).toBe(t>0);
    expect(app.enabled("split")).toBe(segments.some(s=>s.start<t && t<s.end));
    return ops;
  }
  await move(.0625);
  // Same cue and same button states. Only the moving parts should update.
  const interior=[await move(.125),await move(.1875),await move(.25)];
  expect(app.shows("Cue 0")).toBe(true);
  expect(app.shows("00:00.25 / 08:32.00")).toBe(true);
  for(const t of [.875,.9375,1,1.125,0,511,511.125,512]) await move(t);
  await app.touch([{id:1,actions:[{type:"up"}]}]);
  await app.wait(1200);
  expect(app.shows("08:32.00 / 08:32.00")).toBe(true);
  expect(app.shows("00:00.00 – 08:32.00")).toBe(true);
  expect(app.requests().length).toBe(requests);
  expect(app.enabled("undo")).toBe(false);
  return interior;
}

test("Unchanged playhead controls dispatch no more work across many cuts and cues than one clip",async()=>{
  const single=await scrub(1,16);
  const dense=await scrub(512,1024);
  expect(dense).toEqual(single);
});

