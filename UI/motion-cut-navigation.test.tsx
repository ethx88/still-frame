import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";
import { sourceToOutput, outputToSource, type Project } from "../Core/timeline.mjs";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
async function jump(app:App,seconds:number) {
  await app.type("timecode",String(seconds));
  await app.press("jump");
}
for (const host of ["web","macos"] as const) for (const offgrid of [false,true]) {
  test("Motion cut presentation commands "+host+" "+(offgrid?"offgrid":"aligned"),async()=>{
    const delta=offgrid ? .001 : 0;
    const segments=[{start:0,end:31/60+delta,rate:1},
      {start:1.2,end:106/60-delta,rate:1},{start:2.4,end:176/60,rate:1}];
    const project={duration:4,screen:"screen.mov",segments,style:{aspect:"source"},zooms:[],captions:[]} as Project;
    const base={phase:"editing",projectId:"fixture",project,sourceUrl:origin+"/media/source/fixture.mov",
      export:{state:"idle"},previewProfiles:true,motionEpoch:"a".repeat(32)};
    let count=0,preview:any={state:"idle"};
    const app=await open("./main.tsx",{platform:host,width:1160,height:720,clock:{},network:{
      [api+"status"]:()=>({body:{...base,preview}}),
      ["POST "+api+"preview"]:req=>{
        const p=JSON.parse(req.body??"{}"),own=p.profile?{profile:p.profile,attempt:p.requestId}:{};
        count++;preview={...own,state:"done",rev:String(count),url:origin+"/media/preview/v"+count+".mp4"};
        return {body:{...base,preview:{...own,state:"running",progress:0}}};
      }
    }});
    await app.waitFor("editor");
    await app.press("tab-Motion");await app.press("render-motion-draft");
    await app.waitFor("Motion Draft ready · 60 fps.");
    const first=sourceToOutput(project,segments[1].start)!,second=sourceToOutput(project,segments[2].start)!;
    const expectedFirst=host==="web" && !offgrid ? .517 : first;
    const expectedSecond=host==="web"?1.084:second;
    // The paired trace script checks actual Seek commands, not just UI text.
    async function cut(button:string,expected:number) {
      console.log("MOTION-CUT-BEGIN",JSON.stringify([expected]));
      await app.press(button);
      console.log("MOTION-CUT-END");
      expect(app.enabled("split")).toBe(false);
    }
    await jump(app,.1);
    await cut("next-cut",expectedFirst);
    await cut("next-cut",expectedSecond);
    expect(app.enabled("next-cut")).toBe(false);
    await app.press("mark-in");
    expect(app.texts()).toContain("00:02.40 – 00:04.00");
    await jump(app,1.2);
    await cut("prev-cut",expectedSecond);
    await cut("prev-cut",expectedFirst);
    await cut("prev-cut",0);
    expect(app.enabled("prev-cut")).toBe(false);
    // The typed time entry retains its existing seconds dispatch.
    const typed=1.083;
    await app.type("timecode",String(typed));
    console.log("MOTION-CUT-BEGIN",JSON.stringify([sourceToOutput(project,outputToSource(project,typed))]));
    await app.press("jump");
    console.log("MOTION-CUT-END");
    await app.press("source");await jump(app,.1);
    await cut("next-cut",segments[1].start);
    await cut("next-cut",segments[2].start);
    await app.press("draft");await app.press("render-preview");
    await app.waitFor("Edited preview ready.");
    await jump(app,.1);
    await cut("next-cut",first);
    await cut("next-cut",second);
    expect(app.requests().filter(r=>r.url===api+"project")).toEqual([]);
    expect(app.requests().filter(r=>r.url===api+"preview").length).toBe(2);
  });
}
