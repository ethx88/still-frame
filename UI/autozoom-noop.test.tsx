import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";
const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const project={title:"Auto QA",screen:"screen.mov",events:"events.json",duration:6,
  segments:[{start:0,end:.8,rate:1},{start:1.6,end:2.4,rate:1},{start:3,end:5.5,rate:1}],
  style:{},zooms:[], futureMetadata:{version:1}};
type Scenario="same"|"slot"|"project"|"attempt"|"rev"|"reorder"|"missing-slot";
async function scenario(change:Scenario, platform:"web"|"macos"="web",
                        profile:"motion60"|"draft30"|"legacy"="motion60") {
  let status:any={phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/sample.mov",
    motionEpoch:"d".repeat(32), exportSlot:"a".repeat(32),export:{state:"idle"},preview:{state:"idle"},previewProfiles:true};
  const app=await open("./main.tsx",{platform,width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:status}),
    ["POST "+api+"preview"]:req=>{
      const body=JSON.parse(req.body!);
      const rev=body.profile==="motion60"?"0".repeat(16):"1".repeat(16);
      status={...status,preview:{state:"done",rev,url:origin+"/media/preview/sample.mp4?rev="+rev,
        ...(body.profile?{profile:body.profile,attempt:body.requestId}:{})}};
      return {body:status};
    },
    ["POST "+api+"autozooms"]:()=>{
      if(change==="slot")status={...status,exportSlot:"b".repeat(32)};
      if(change==="project")status={...status,project:{...status.project,futureMetadata:{version:2}}};
      if(change==="attempt")status={...status,preview:{...status.preview,attempt:"c".repeat(32)}};
      if(change==="rev")status={...status,preview:{...status.preview,rev:"2".repeat(16)}};
      if(change==="reorder")status={...Object.fromEntries(Object.entries(status).reverse())};
      if(change==="missing-slot"){const {exportSlot,...rest}=status;status=rest;}
      return {body:status};
    }
  }});
  await app.waitFor("editor");
  if(profile!=="legacy"){
    await app.press("tab-Motion");await app.press("render-motion-draft");
    await app.waitFor("Rendered draft");
  }
  if(profile!=="motion60"){
    await app.press("render-preview");
    await app.waitFor("Rendered draft");
  }
  await app.type("timecode","0.805");await app.press("jump");
  await app.press("tab-Zoom");await app.press("auto-zoom");
  await app.waitFor("Rebuilt zooms from recorded clicks.");
  expect(app.enabled("undo")).toBe(change==="project");
  expect(app.enabled("save")).toBe(false);
  const expected=change==="same" && platform==="web" && profile!=="legacy";
  expect(app.enabled("draft")).toBe(expected);
  expect(app.shows("Rendered draft")).toBe(expected);
  expect(app.shows(expected?"00:00.80 / 00:04.10":"00:01.60 / 00:06.00")).toBe(true);
  expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([
    ...Array.from({length:profile==="draft30"?2:1},()=>api+"preview"),api+"autozooms"]);
}
test("Exact authoritative unchanged Auto retains owned Motion60 on Web",()=>scenario("same"));
test("Exact authoritative unchanged Auto retains owned profiled Draft30 on Web",()=>scenario("same","web","draft30"));
test("Native unchanged Auto uses previous replacement",()=>scenario("same","macos"));
test("Legacy unprofiled Draft unchanged Auto uses previous replacement",()=>scenario("same","web","legacy"));
for (const change of ["slot","project","attempt","rev","reorder","missing-slot"] as const)
  test("Auto response with "+change+" is not an exact confirmed no-op",()=>scenario(change));
