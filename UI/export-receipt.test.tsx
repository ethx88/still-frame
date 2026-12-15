// NSH UI/receipt checks without real projects or system recording.
import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";
const endpoint="http://127.0.0.1:"+bridgePort+"/api/";
const slot="e".repeat(32), nextSlot="f".repeat(32);
const project={title:"Receipt fixture",duration:2,segments:[{start:0,end:2,rate:1}],screen:"screen.mov",style:{aspect:"16:9"}};
const prior={state:"done",path:"/Movies/older.mp4",requestSlot:"d".repeat(32),requestId:"c".repeat(32)};
type Scenario="running"|"done"|"error"|"never"|"stale"|"new-project"|"disconnect"|"reject"|"replaced";
function fixture(mode:Scenario) {
  let s:any={phase:"idle",exportSlot:slot,export:{state:"idle"},preview:{state:"idle"}};
  let receipt:any, drop=mode==="disconnect", requests=0;
  const app=open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    ["POST "+endpoint+"demo"]:()=>({body:s={...s,phase:"editing",projectId:"first",project,export:prior}}),
    ["POST "+endpoint+"export"]:req=>{
      const {requestId,exportSlot}=JSON.parse(req.body!);
      receipt={requestId,requestSlot:exportSlot};
      if(mode==="reject") return {status:507,body:{error:"Not enough storage to save. Free some space and try again."}};
      if(mode==="stale" || (mode==="replaced" && requests>1)) return {body:{...s,export:prior}};  // Mismatched response is also ambiguous.
      return {error:"Synthetic lost response"};
    },
    [endpoint+"status"]:()=>{
      if(!receipt) return {body:s};
      requests++;
      if(drop) return {error:"Synthetic status connection unavailable"};
      if(mode==="never" || mode==="reject") return {body:s};
      const accepted={...s,exportSlot:nextSlot};
      if(mode==="new-project") return {body:{...accepted,projectId:"other",project:{...project,title:"Other project"},
        export:{...receipt,state:"done",path:"/Movies/unrelated-project.mp4"}}};
      if(mode==="stale" || (mode==="replaced" && requests>1)) return {body:{...accepted,export:{...receipt,requestSlot:nextSlot,state:"done",path:"/Movies/unrelated-task.mp4"}}};
      if((mode==="running" || mode==="replaced") && requests===1) return {body:{...accepted,export:{...receipt,state:"running",progress:.5}}};
      return {body:{...accepted,export:mode==="error"?{...receipt,state:"error",message:"Export failed: synthetic encoder error"}
        :{...receipt,state:"done",path:"/Movies/current.mp4"}}};
    }
  }});
  return {app,reconnect:()=>{drop=false}};
}
for(const mode of ["running","done","disconnect"] as const) {
  test("export checks its own "+mode+" receipt without sending again",async()=>{
    const f=fixture(mode), app=await f.app;
    await app.press("demo"); await app.waitFor("editor");
    await app.press("export-mp4");
    if(mode==="running") await app.waitFor("Exporting MP4 / H.264 · 1920 × 1080  50%");
    if(mode==="disconnect") {
      await app.waitFor("Local recorder unavailable. Retrying…");
      expect(app.enabled("export-mp4")).toBe(false);
      expect(app.enabled("projects")).toBe(true);
      await app.wait(1800);
      expect(app.shows("Copy path")).toBe(false);
      f.reconnect();
    }
    await app.waitFor("Copy path");
    await app.press("Copy path");
    expect(app.clipboard()).toBe("/Movies/current.mp4");
    expect(app.requests().filter(x=>x.url===endpoint+"export").length).toBe(1);
    expect(app.enabled("export-mp4")).toBe(true);
  });
}
const outcomes={
  error:"Export failed: synthetic encoder error",
  never:"Could not confirm the export. Check the project output before retrying.",
  replaced:"Could not confirm the export. Check the project output before retrying.",
  stale:"Could not confirm the export. Check the project output before retrying.",
  "new-project":"Project changed before the export could be confirmed. Check the original project output.",
  reject:"Not enough storage to save. Free some space and try again."
} as const;
for(const mode of Object.keys(outcomes) as (keyof typeof outcomes)[]) {
  test("export does not guess success: "+mode,async()=>{
    const {app:opened}=fixture(mode), app=await opened;
    await app.press("demo"); await app.waitFor("editor");
    await app.press("export-mp4");
    await app.waitFor(outcomes[mode]);
    if(mode==="new-project") expect(app.value("project-title")).toBe("Other project");
    expect(app.shows("Copy path")).toBe(false);
    expect(app.enabled("export-mp4")).toBe(true);
    await app.wait(1800);
    expect(app.requests().filter(x=>x.url===endpoint+"export").length).toBe(1);
    expect(app.requests().filter(x=>x.url===endpoint+"status").length).toBe(mode==="replaced"?3:2);
  });
}
