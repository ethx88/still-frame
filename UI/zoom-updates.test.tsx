import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort;
async function navigate(cuts:number,count:number) {
  const segments=Array.from({length:cuts},(_,i)=>({start:i*512/cuts,end:(i+1)*512/cuts-.125,rate:1}));
  const zooms=Array.from({length:count},(_,i)=>({start:i,end:i+.75,scale:i%2?1.5:2,x:i%2?.25:.75,y:.5}));
  const project={duration:512,screen:"screen.mov",segments,zooms,style:{aspect:"source"},captions:[]};
  const state={phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/demo.mov",
    export:{state:"idle"},preview:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [origin+"/api/status"]:{body:state,delay:30}
  }});
  await app.waitFor("editor");
  const before=app.requests().length;
  const check=(n:number)=>{
    expect(app.shows(n+" / "+count)).toBe(true);
    expect(app.shows("00:0"+(n-1)+".37 / 08:32.00")).toBe(true);
    expect(app.shows("00:0"+(n-1)+".00 – 00:0"+(n-1)+".75")).toBe(true);
  };
  await app.press("tab-Zoom");
  await app.press("next-zoom"); check(1);
  await app.press("next-zoom"); check(2);
  // Compare interior items so that neither navigation button changes state.
  const ops:number[]=[];
  for (const n of [3,2]) {
    const start=app.workCounts().ops;
    await app.press(n===3?"next-zoom":"prev-zoom");
    ops.push(app.workCounts().ops-start);
    check(n);
  }
  await app.press("tab-Frame"); await app.press("tab-Zoom"); check(2);
  const width=app.layout("zooms")!.width;
  await app.press("zooms",{position:{x:width*511/512,y:12}});
  expect(app.shows("Choose zoom")).toBe(true);
  await app.press("next-zoom"); check(1);
  await app.wait(1200);
  expect(app.requests().length).toBe(before);
  expect(app.enabled("undo")).toBe(false);
  return ops;
}

for(const cuts of [96,512]) {
  test("Zoom selection dispatch stays bounded with "+cuts+" cuts",async()=>{
    const sparse=await navigate(cuts,48);
    const dense=await navigate(cuts,500);
    expect(dense).toEqual(sparse);
  });
}

