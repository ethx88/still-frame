import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";

const endpoint = "http://127.0.0.1:" + bridgePort + "/api/";
const slot = "8".repeat(32);
const project = { title:"Copy receipt fixture", screen:"screen.mov", duration:2,
  segments:[{start:0,end:2,rate:1}], style:{aspect:"16:9"} };
type Result = "written"|"failed";
type Copy = {path:string; resolve:(result:Result)=>void};
const error = "Copy failed. Select the path in the status bar instead.";
function fixture() {
  let notice:((copy:Copy)=>void) | undefined;
  let exports = 0;
  const listed = ["a","b"].map((id)=>({id,title:"Project-"+id,duration:2,updatedAt:"2026-12-16T00:00:00Z"}));
  let current:any = {phase:"idle",exportSlot:slot,export:{state:"idle"},preview:{state:"idle"}};
  function useProject(id:string) {
    current={...current,phase:"editing",projectId:id,project:{...project,title:"Project-"+id},export:{state:"idle"}};
    return {body:current};
  }
  const app = open("./main.tsx",{platform:"linux",width:1040,height:660,clock:{},
    modules:{"nsh":{"Clipboard.writeText":(path:string)=>new Promise<Result>((resolve)=>{
      const started=notice;
      notice=undefined;
      if (!started) throw Error("Unexpected clipboard call");
      started({path,resolve});
    })}},
    network:{
      [endpoint+"status"]:()=>({body:current}),
      [endpoint+"projects"]:{body:{projects:listed}},
      ["POST "+endpoint+"open"]:(req)=>useProject(JSON.parse(req.body!).id),
      ["POST "+endpoint+"demo"]:()=>useProject("a"),
      ["POST "+endpoint+"export"]:(req)=>{
        const request=JSON.parse(req.body!);
        const path="/Movies/"+current.projectId+"-"+ ++exports+".mp4";
        return {body:current={...current,export:{state:"done",path,requestId:request.requestId,requestSlot:request.exportSlot}}};
      }
    }});
  async function copy(app:App) {
    const begun=new Promise<Copy>((resolve)=>{ notice=resolve; });
    const pressed=app.press("Copy path");
    const pending=await begun;
    return {path:pending.path,async reply(result:Result) {pending.resolve(result);await pressed;}};
  }
  return {app,copy,exports:()=>exports};
}
async function first() {
  const f=fixture(), app=await f.app;
  await app.press("demo"); await app.waitFor("editor");
  await app.press("export-mp4"); await app.waitFor("Saved   /Movies/a-1.mp4");
  return {f,app};
}

test("late copy success after opening another project does not change its footer",async()=>{
  const {f,app}=await first(), pending=await f.copy(app);
  expect(pending.path).toBe("/Movies/a-1.mp4");
  const leaving=app.press("projects"); await app.waitFor("open-b");
  const opening=app.press("open-b"); await app.waitFor("editor");
  expect(app.value("project-title")).toBe("Project-b");
  await pending.reply("written"); await leaving; await opening;
  expect(app.shows("All changes saved")).toBe(true);
  expect(app.shows("Path copied")).toBe(false);
  expect(app.shows("Copy path")).toBe(false);
  expect(f.exports()).toBe(1);
});

test("stale copy failure cannot replace a newer export receipt in the same project",async()=>{
  const {f,app}=await first(), pending=await f.copy(app);
  const exporting=app.press("export-mp4"); await app.waitFor("Saved   /Movies/a-2.mp4");
  await pending.reply("failed"); await exporting;
  expect(app.shows("Saved   /Movies/a-2.mp4")).toBe(true);
  expect(app.shows("Copy path")).toBe(true);
  expect(app.shows(error)).toBe(false);
  const second=await f.copy(app);
  expect(second.path).toBe("/Movies/a-2.mp4");
  await second.reply("written"); await app.waitFor("Path copied   /Movies/a-2.mp4");
  expect(f.exports()).toBe(2);
});

test("current clipboard refusal leaves the returned path selectable and retryable",async()=>{
  const {f,app}=await first(), failed=await f.copy(app);
  await failed.reply("failed");
  await app.waitFor(error+"   /Movies/a-1.mp4");
  expect(app.shows("Copy path")).toBe(true);
  const retry=await f.copy(app);
  expect(retry.path).toBe(failed.path);
  await retry.reply("written"); await app.waitFor("Path copied   /Movies/a-1.mp4");
  expect(f.exports()).toBe(1);
});

test("a superseded copy of the same receipt cannot override the latest outcome",async()=>{
  const {f,app}=await first(), older=await f.copy(app), newer=await f.copy(app);
  expect(older.path).toBe(newer.path);
  await newer.reply("written");
  await older.reply("failed");
  expect(app.shows("Path copied   /Movies/a-1.mp4")).toBe(true);
  expect(app.shows(error)).toBe(false);
  expect(f.exports()).toBe(1);
});
