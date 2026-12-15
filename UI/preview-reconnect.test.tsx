import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const slot="a".repeat(32), project={title:"Demo",screen:"screen.mov",duration:3,
  segments:[{start:0,end:1,rate:2},{start:2,end:3,rate:.5}],captions:[],zooms:[],style:{}};
const s={phase:"editing",projectId:"A",project,sourceUrl:origin+"/media/source/A",
  preview:{state:"idle"},export:{state:"idle"},exportSlot:slot};
const done=(rev:string,urlRev=rev)=>({state:"done",rev,url:origin+"/media/preview/A/"+urlRev});
type Rejoin="old"|"new"|"busy"|"wrongSlot"|"wrongIdentity"|"other"|"mac";
async function fixture(mode:Rejoin) {
  let offline=false, attempts=0, current:any=s;
  const app=await open("./main.tsx",{platform:mode==="mac"?"macos":"web",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>offline ? {error:"No response"} : {body:current},
    ["POST "+api+"preview"]:()=>{
      if(++attempts===1) return {body:current={...s,preview:{state:"running"}}};
      offline=true;
      return {error:"No response"};
    }
  }});
  await app.waitFor("editor");
  await app.press("render-preview");
  await app.waitFor("Rendering preview…");
  current={...s,preview:done("old")};
  await app.waitFor("Rendered draft");
  await app.type("timecode","1.3"); await app.press("jump");
  expect(app.shows("00:01.30 / 00:02.50")).toBe(true);
  await app.press("render-preview"); await app.waitFor("Local recorder unavailable. Retrying…");
  expect(app.enabled("draft")).toBe(false);
  expect(app.enabled("export-mp4")).toBe(false);
  expect(app.shows("00:02.40 / 00:03.00")).toBe(true);
  const next={
    old:{...s,preview:done("old")},new:{...s,preview:done("new")},busy:{...s,preview:{state:"running"}},
    wrongSlot:{...s,exportSlot:"b".repeat(32),preview:done("old")},
    wrongIdentity:{...s,preview:done("new","old")},
    other:{...s,projectId:"B",project:{...project,title:"Other"},sourceUrl:origin+"/media/source/B",preview:{state:"idle"}},
    mac:{...s,preview:done("old")},
  }[mode];
  current=next; offline=false;
  await app.wait(850);
  return {app,finish:async()=>{current={...s,preview:done("new")};await app.wait(850);}};
}

for(const mode of ["old","new","busy","wrongSlot","wrongIdentity","other","mac"] as const)
  test("Preview reconnect does not replay a POST or reopen an unverified URL: "+mode,async()=>{
    const {app,finish}=await fixture(mode);
    const allowed=mode==="old" || mode==="new";
    expect(app.shows("Source · frame guide")).toBe(true);
    expect(app.enabled("draft")).toBe(allowed);
    expect(app.shows("Play")).toBe(true);
    if(mode==="busy") {
      await finish();
      expect(app.shows("Source · frame guide")).toBe(true);
      expect(app.enabled("draft")).toBe(true);
    }
    if(mode==="other") expect(app.value("project-title")).toBe("Other");
    if(allowed || mode==="busy") {
      await app.type("timecode","2.55"); await app.press("jump");
      await app.press("draft");
      expect(app.shows("Rendered draft")).toBe(true);
      expect(app.shows("00:01.60 / 00:02.50")).toBe(true);
      expect(app.shows("Play")).toBe(true);
    }
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"preview",api+"preview"]);
  });

