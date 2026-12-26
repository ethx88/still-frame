import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";
import { sourceToOutput, outputToSource, type Project } from "../Core/timeline.mjs";

const origin = "http://127.0.0.1:" + bridgePort, api = origin + "/api/";
const clips = [{start:0,end:5/60,rate:1},{start:.75,end:1.75,rate:1},{start:2.4,end:3.4,rate:1}];
const project = {duration:4,screen:"screen.mov",segments:clips,style:{aspect:"source"},zooms:[],captions:[]} as Project;
const draftSeconds = (t:number) => sourceToOutput(project,outputToSource(project,t))!;
async function jump(app:App,t:number|string) {
  await app.type("timecode",String(t)); await app.press("jump");
}
for (const host of ["web","macos"] as const) {
  test("Independent one-second buttons on exact Motion60 and unchanged other clocks (" + host + ")", async()=>{
    let count=0, preview:any={state:"idle"};
    const base={phase:"editing",projectId:"fixture",project,sourceUrl:origin+"/media/source/fixture.mov",
      export:{state:"idle"},previewProfiles:true,motionEpoch:"a".repeat(32)};
    const app=await open("./main.tsx",{platform:host,width:1160,height:720,clock:{},network:{
      [api+"status"]:()=>({body:{...base,preview}}),
      ["POST "+api+"preview"]:req=>{
        const b=JSON.parse(req.body??"{}"), own=b.profile?{profile:b.profile,attempt:b.requestId}:{};
        count++;preview={...own,state:"done",rev:String(count),url:origin+"/media/preview/v"+count+".mp4"};
        return {body:{...base,preview:{...own,state:"running",progress:0}}};
      }
    }});
    await app.waitFor("editor");
    await app.press("tab-Motion");await app.press("render-motion-draft");
    await app.waitFor("Motion Draft ready · 60 fps.");
    async function move(button:string,expected:number) {
      console.log("MOTION-NUDGE-BEGIN",JSON.stringify([expected]));
      await app.press(button);
      console.log("MOTION-NUDGE-END");
    }
    // Start at the first exact inverse-mapped cut; +1 lands at the second.
    await jump(app,.01);await app.press("next-cut");
    const forward = sourceToOutput(project,clips[1].start)!+1;
    const reverse = draftSeconds(forward)-1;
    await move("forward",host==="web"?1.084:draftSeconds(forward));
    await move("back",host==="web"?.084:draftSeconds(reverse));
    // A typed off-grid anchor, including grid-near but non-equal, retains the
    // same ordinary seconds arithmetic and never borrows the prior key run.
    for (const typed of [.041, "0.0833333333333"] as const) {
      await jump(app,typed);
      const a=draftSeconds(Number(typed)), b=draftSeconds(a+1);
      await move("forward",b);await move("back",draftSeconds(b-1));
    }
    await jump(app,.02);await move("back",0);
    const duration=sourceToOutput(project,clips[2].end)!;
    await jump(app,1.8);await move("forward",duration);
    // At logical EOF no new picture is promised; the old seconds branch
    // (and native) stays intact. Source and ordinary Draft30 also unchanged.
    await move("back",draftSeconds(duration-1));
    await app.press("source");await jump(app,.25);
    await move("forward",1.25);await move("back",.25);
    await app.press("draft");await app.press("render-preview");
    await app.waitFor("Edited preview ready.");await jump(app,.041);
    await move("forward",draftSeconds(draftSeconds(.041)+1));
    await move("back",draftSeconds(draftSeconds(draftSeconds(.041)+1)-1));
    expect(app.requests().filter(r=>r.url===api+"project")).toEqual([]);
    expect(app.requests().filter(r=>r.url===api+"preview").length).toBe(2);
  });
}
