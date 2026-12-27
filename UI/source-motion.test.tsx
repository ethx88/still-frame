import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";
import {sourceMotionDisplaySeek} from "./source-motion";
const api="http://127.0.0.1:"+bridgePort+"/api/";
const media="http://127.0.0.1:"+bridgePort+"/media/";
const fixtureProject={title:"Original motion",screen:"screen.mov",duration:4,
  segments:[{start:0,end:4,rate:1}],style:{aspect:"16:9"}};
function fixture(){
  const state={phase:"editing",projectId:"p-a",project:fixtureProject,motionEpoch:"e".repeat(32),
    sourceUrl:media+"source/file.mov",export:{state:"idle"},preview:{state:"done",url:media+"preview/render.mp4",rev:"ready"}};
  let opened=false;
  const canceled:object[]=[];
  const requests:{ input:any; answer:(reply:any)=>void }[]=[];
  let onRequest:(()=>void)|undefined, onCancel:(()=>void)|undefined;
  const nextRequest=()=>new Promise<void>(done=>{onRequest=done;});
  const nextCancel=()=>new Promise<void>(done=>{onCancel=done;});
  const app=open("./main.tsx",{platform:"linux",width:1024,height:660,clock:{},network:{
    [api+"status"]:()=>({body:opened ? {...state} : {phase:"idle",export:{state:"idle"},preview:{state:"idle"}}}),
    ["POST "+api+"demo"]:()=>{opened=true;return {body:state};},
    ["POST "+api+"source-motion"]:(req)=>new Promise(resolve=>{
      requests.push({input:JSON.parse(req.body!),answer:(reply:any)=>resolve({body:reply})});
      onRequest?.();onRequest=undefined;
    }),
    ["POST "+api+"source-motion/cancel"]:(req)=>{
      canceled.push(JSON.parse(req.body!));onCancel?.();onCancel=undefined;return {body:{ok:true}};
    },
  }});
  return {app,canceled,requests,nextRequest,nextCancel};
}
const report=(id:string)=>({requestId:id,samples:177,intervals:176,longIntervals:1,meanMs:16.950758,worstMs:66.666667,worstAt:1.983333});
test("Motion reads only the explicit Source range and measured target, with an explicit jump",async()=>{
  const {app:ready,requests,canceled,nextRequest,nextCancel}=fixture(),app=await ready;
  await app.press("demo");await app.waitFor("editor");
  await app.press("tab-Motion");
  expect(app.shows("Check motion")).toBe(true);
  expect(app.shows("Only gaps between two frame times inside In / Out count.")).toBe(true);
  expect(requests.length).toBe(0);
  await app.press("motion-fps-60");
  const observed=nextRequest(), pending=app.press("motion-check");await observed;
  const {input,answer}=requests[0]!;
  expect(input).toEqual({projectId:"p-a",epoch:"e".repeat(32),requestId:input.requestId,fps:60,startUs:0,endUs:4000000});
  answer(report(input.requestId));
  await pending;await app.waitFor("motion-worst");
  expect(app.shows("66.67 ms")).toBe(true);
  expect(app.shows("1 long of 176 intervals")).toBe(true);
  // Pressing the already chosen target is not a reset or a new check.
  await app.press("motion-fps-60");
  expect(app.shows("1 long of 176 intervals")).toBe(true);
  expect(requests.length).toBe(1);
  expect(canceled.length).toBe(0);
  await app.wait(1500);
  expect(app.shows("66.67 ms")).toBe(true);
  expect(canceled.length).toBe(0);
  expect(app.shows("00:00.00 / 00:04.00")).toBe(true);
  await app.press("motion-worst-jump");
  expect(app.shows("00:01.98 / 00:04.00")).toBe(true);
  expect(requests.length).toBe(1);
  expect(canceled.length).toBe(0);
});
test("Changing target or leaving Motion cancels the old check and hides its late reply",async()=>{
  const {app:ready,requests,canceled,nextRequest,nextCancel}=fixture(),app=await ready;
  await app.press("demo");await app.waitFor("editor");await app.press("tab-Motion");await app.press("motion-fps-60");
  const firstRequest=nextRequest(), p=app.press("motion-check");await firstRequest;
  const firstCancel=nextCancel(), change=app.press("motion-fps-30");await firstCancel;
  expect(canceled.length).toBe(1);
  const old=requests[0]!;old.answer(report(old.input.requestId));await p;await change;
  expect(app.shows("motion-result")).toBe(false);
  const secondRequest=nextRequest(), q=app.press("motion-check");await secondRequest;
  const secondCancel=nextCancel(), leave=app.press("tab-Frame");await secondCancel;
  expect(canceled.length).toBe(2);
  const second=requests[1]!;second.answer(report(second.input.requestId));await q;await leave;
  await app.press("tab-Motion");
  expect(app.shows("motion-result")).toBe(false);
  expect(app.shows("motion-error")).toBe(false);
});


test("Only bounded fractional-millisecond packet reports have a Source presentation hint",()=>{
  expect(sourceMotionDisplaySeek(1.983333,66.666667,6)).toBe(1.984);
  expect(sourceMotionDisplaySeek(2.016667,2,6)).toBe(2.017);
  expect(sourceMotionDisplaySeek(1.999999,2,3)).toBe(2);
  for(const [at,ms,end] of [
    [2,50,6],[0,50,6],[.003333,1.666667,1],[1.983333,1.999999,6],
    [1.983333,70,1.984],[1.9833333,50,6],[-.001001,20,6],
    [NaN,20,6],[.1,Infinity,6],[.1,null,6],[1.983333,50,Infinity]
  ] as Array<[number,number|null,number]>) expect(sourceMotionDisplaySeek(at,ms,end)).toBe(undefined);
});
