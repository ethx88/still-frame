import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";
const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";

for(const count of [96,512]) test("Out drag without a selected clip: "+count+" cuts",async()=>{
  const segments=Array.from({length:count},(_,i)=>({start:i*128/count,end:(i+1)*128/count,rate:1}));
  const project={duration:128,screen:"screen.mov",segments,style:{aspect:"source"},zooms:[],captions:[]};
  const state={phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/demo.mov",
    export:{state:"idle"},preview:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [api+"status"]:{body:state},
    ["POST "+api+"project"]:req=>({body:{...state,project:JSON.parse(req.body!).project}})
  }});
  await app.waitFor("editor");
  const before=app.requests().length;
  const target="role:adjustable[Out point]";
  for(const dx of [-10,10]) {
    const knob=app.layout(target)!;
    // tests/check-range-updates.py counts the release build's actual operations.
    console.log("RANGE-BEGIN",count,dx);
    await app.touch([{id:1,actions:[{type:"down",target}]}]);
    for(let i=1;i<=12;i++) await app.touch([{id:1,actions:[{type:"move",
      position:{x:knob.width/2+dx*i,y:knob.height/2}}]}]);
    await app.touch([{id:1,actions:[{type:"up"}]}]);
    console.log("RANGE-END");
    expect(app.shows(dx<0?"00:00.00 – 01:42.73":"00:00.00 – 02:08.00")).toBe(true);
    expect(app.accessibility("id:speed-1")?.selected).toBe(true);
  }
  await app.wait(1200);
  expect(app.requests().length).toBe(before);
  expect(app.enabled("undo")).toBe(false);

  const index=count*3/8;
  const hit=(i:number)=>app.press("clips",{position:{x:app.layout("clips")!.width*(i+.5)/count,y:12}});
  await hit(index-1);
  await hit(index);
  const span=count===512?"00:48.00 – 00:48.25":"00:48.00 – 00:49.33";
  expect(app.shows(span)).toBe(true);
  await app.press("speed-2"); await app.wait(1200);
  expect(app.accessibility("id:speed-2")?.selected).toBe(true);
  await app.press("undo"); await app.wait(1200);
  expect(app.accessibility("id:speed-1")?.selected).toBe(true);
  expect(app.shows(span)).toBe(true);
  const saves=app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project.segments);
  expect(saves).toEqual([segments.map((s,i)=>i===index?{...s,rate:2}:s),segments]);
});
