import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";
const api="http://127.0.0.1:"+bridgePort+"/api/";
async function editor(platform:"web" | "macos"="web") {
  let project={title:"Demo with mic",screen:"screen.mov",mic:"mic.m4a",duration:3,
    segments:[{start:0,end:3,rate:1}],style:{systemVolume:1,micVolume:1},captions:[],zooms:[]};
  const status=()=>({phase:"editing",projectId:"demo",project,exportSlot:"1".repeat(32),preview:{state:"idle"},export:{state:"idle"}});
  let reject=false;
  const attempts:{systemVolume:number;micVolume:number}[]=[];
  const app=await open("./main.tsx",{width:1000,height:660,platform,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"project"]:req=>{
      const {project:next,projectId}=JSON.parse(req.body!);
      expect(projectId).toBe("demo");
      attempts.push({systemVolume:next.style.systemVolume,micVolume:next.style.micVolume});
      if(reject) return {delay:600,status:503,body:{error:"Save failed."}};
      project=next;
      return {delay:600,body:status()};
    },
  }});
  await app.waitFor("editor"); await app.press("tab-Mix");
  if(platform==="web") {
    // Anchor at a known text input. The three present Web coordinate-only
    // lane backgrounds (Video, Zoom, Text) are no longer Tab stops.
    // The focused thumb must still be System audio; the saving label and
    // exact two-channel request assertions below enforce that target.
    await app.type("timecode","0.2"); await app.clear("timecode");
    for(let i=0;i<23;i++) await app.keyboard.press("tab"); // System audio thumb
  }
  return {app,attempts,reject:(v:boolean)=>{reject=v;}};
}
test("Web Mix keeps keyboard focus for its own save, but never writes while saving",async()=>{
  const {app,attempts}=await editor();
  await app.keyboard.press("right");
  await app.waitFor("Saving…");
  expect(app.accessibility("label:System audio · Saving")?.disabled).toBe(false);
  expect(app.accessibility("label:System audio · Saving")?.value).toBe("1.05");
  expect(app.accessibility("label:Microphone")?.disabled).toBe(true);
  expect(app.accessibility("label:Microphone")?.value).toBe("1");
  await app.keyboard.press("right");
  await app.waitFor("Project saved.");
  await app.keyboard.press("right");
  await app.waitFor("Saving…");
  await app.keyboard.press("tab"); // leave the slider first; no focus restoration
  await app.waitFor("Project saved.");
  await app.keyboard.press("right"); // not on the slider anymore
  await app.wait(1800);
  expect(attempts).toEqual([{systemVolume:1.05,micVolume:1},{systemVolume:1.1,micVolume:1}]);
});
test("Web Mix save failure keeps its warning and does not retry a key edit",async()=>{
  const {app,attempts,reject}=await editor();
  reject(true);
  await app.keyboard.press("right");
  await app.waitFor("Save failed.");
  reject(false);
  await app.wait(1350);
  expect(attempts).toEqual([{systemVolume:1.05,micVolume:1}]);
  expect(app.shows("Save failed.")).toBe(true);
  await app.keyboard.press("left"); // new explicit keyboard edit, same target
  await app.waitFor("Project saved.");
  expect(attempts).toEqual([{systemVolume:1.05,micVolume:1},{systemVolume:1,micVolume:1}]);
});
test("Native-platform headless fixture keeps both Mix sliders disabled while saving",async()=>{
  const {app,attempts}=await editor("macos");
  await app.press("system-plus");
  await app.waitFor("Saving…");
  expect(app.accessibility("label:System audio")?.disabled).toBe(true);
  expect(app.accessibility("label:Microphone")?.disabled).toBe(true);
  expect(app.shows("System audio · Saving")).toBe(false);
  await app.waitFor("Project saved.");
  expect(attempts).toEqual([{systemVolume:1.05,micVolume:1}]);
});

test("Web Mix cancels a held pointer through an unrelated save",async()=>{
  const {app,attempts}=await editor();
  await app.press("system-plus");
  await app.dragAndHold("role:adjustable[Microphone]",{x:40});
  await app.waitFor("Saving…");
  expect(app.accessibility("label:System audio")?.disabled).toBe(true);
  expect(app.accessibility("label:Microphone")?.disabled).toBe(true);
  await app.waitFor("Project saved.");
  await app.drop();
  await app.wait(1500);
  expect(attempts).toEqual([{systemVolume:1.05,micVolume:1}]);
});
