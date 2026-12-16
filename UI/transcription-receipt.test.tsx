import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";
const endpoint="http://127.0.0.1:"+bridgePort+"/api/";
const slot="6".repeat(32), next="7".repeat(32);
const project={title:"Synthetic transcript",screen:"screen.mov",mic:"mic.m4a",duration:3,
  segments:[{start:0,end:3,rate:1}],captions:[],style:{aspect:"16:9"}};
const cues=[{start:.7,end:2,text:"Chào bình minh"}];
const srt="1\n00:00:00,120 --> 00:00:00,300\nManual draft\n";
type Scenario="done"|"running"|"wrong-job"|"rejected"|"offline";
function fixture(mode:Scenario) {
  const initial={phase:"editing",projectId:"p",project,exportSlot:slot,transcriptionReceipts:true,
    export:{state:"idle"},preview:{state:"idle"},transcription:{available:true,state:"idle"}};
  let current:any={phase:"idle",exportSlot:slot,transcriptionReceipts:true};
  let transcriptRequests=0, saves=0, statusReads=0, canRead=mode!=="offline";
  let request:any;
  const app=open("./main.tsx",{platform:"linux",width:1050,height:680,clock:{},network:{
    [endpoint+"status"]:()=>{
      if(!request) return {body:current};
      statusReads++;
      if(!canRead) return {error:"Synthetic status loss"};
      if(mode==="rejected") return {body:current};
      return {body:{...current,exportSlot:next,project:statusReads===1 && mode==="running"?project:{...project,captions:cues},
        transcription:{available:true,state:statusReads===1 && mode==="running"?"running":"done",
          requestId:mode==="wrong-job"?"2".repeat(32):request.requestId,requestSlot:slot}}};
    },
    [endpoint+"projects"]:{body:{projects:[{id:"p",title:project.title,duration:3,updatedAt:"2026-12-16T00:00:00Z"}]}},
    ["POST "+endpoint+"demo"]:()=>({body:current=initial}),
    ["POST "+endpoint+"open"]:()=>{
      request=undefined;
      return {body:current={...initial,exportSlot:next}};
    },
    ["POST "+endpoint+"transcribe"]:req=>{
      transcriptRequests++;
      request=JSON.parse(req.body!);
      expect(request.projectId).toBe("p");
      expect(request.exportSlot).toBe(slot);
      if(mode==="rejected") return {status:503,body:{error:"Configure a local Whisper model with STILLFRAME_WHISPER_MODEL."}};
      return {error:"Synthetic POST acknowledgement loss"};
    },
    ["POST "+endpoint+"project"]:req=>{
      saves++;
      const value=JSON.parse(req.body!).project;
      expect(value.captions).toEqual(mode==="rejected"?[]:cues);
      const receipt=mode==="rejected"?initial.transcription:{state:"done",available:true,requestId:request.requestId,requestSlot:slot};
      return {body:current={...initial,project:value,exportSlot:next,transcription:receipt}};
    }
  }});
  return {app,transcriptRequests:()=>transcriptRequests,saves:()=>saves,checkConnected:()=>{canRead=true;}};
}

async function start(mode:Scenario, draft=true) {
  const f=fixture(mode), app=await f.app;
  await app.press("demo");await app.waitFor("editor");await app.press("tab-Text");
  if(draft) {await app.press("paste-srt");await app.type("srt-input",srt);}
  await app.press("transcribe");
  return {f,app};
}
for(const mode of ["done","running","offline"] as const) {
  test("local transcript recovers a matching "+mode+" receipt without replaying or wiping the SRT draft",async()=>{
    const {f,app}=await start(mode);
    if(mode==="offline") {
      await app.waitFor("Local recorder unavailable. Retrying…");f.checkConnected();
    }
    if(mode!=="done") await app.wait(900);
    await app.waitFor("next-caption");
    expect(app.value("srt-input")).toBe(srt);
    expect(app.shows("transcribe")).toBe(false);
    await app.press("tab-Frame");await app.press("id:aspect-1:1");await app.wait(1500);
    expect(f.saves()).toBe(1);expect(f.transcriptRequests()).toBe(1);
  });
}

test("an unrelated transcript never authorizes writes; reopening restores the editor",async()=>{
  const {f,app}=await start("wrong-job",false);
  await app.waitFor("Could not confirm local transcription. Reopen this project from Projects before editing.");
  expect(app.shows("next-caption")).toBe(false);
  await app.press("tab-Frame");
  expect(app.enabled("id:aspect-1:1")).toBe(false);
  expect(app.enabled("export-mp4")).toBe(false);
  await app.press("projects");await app.waitFor("open-p");await app.press("open-p");await app.waitFor("editor");
  expect(app.enabled("id:aspect-1:1")).toBe(true);
  expect(f.saves()).toBe(0);expect(f.transcriptRequests()).toBe(1);
});

test("a definite setup failure leaves the manual import and editor available",async()=>{
  const {f,app}=await start("rejected");
  await app.waitFor("Configure a local Whisper model with STILLFRAME_WHISPER_MODEL.");
  expect(app.value("srt-input")).toBe(srt);
  expect(app.enabled("import-srt")).toBe(true);
  await app.press("tab-Frame");await app.press("id:aspect-1:1");await app.wait(1500);
  expect(f.saves()).toBe(1);expect(f.transcriptRequests()).toBe(1);
});
