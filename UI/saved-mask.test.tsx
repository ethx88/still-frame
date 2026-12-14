import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const idle={phase:"idle",export:{state:"idle"},preview:{state:"idle"}};
const box={start:0,end:3,x:.2,y:.3,width:.25,height:.2};
const tracking={keyframes:[{t:0,x:.2,y:.3},{t:2,x:.4,y:.3}],lost:[{start:1,end:2}]};

for(const kind of ["empty","solid","blur","highlight","tracked solid","tracked blur","tracked highlight","entirely lost"]) {
  test("Projects → Open saved masks: "+kind,async()=>{
    const noSamples=kind==="entirely lost";
    const tracked=kind.startsWith("tracked ");
    const masks=kind==="empty"?[]:noSamples?
      [{...box,kind:"solid",tracking:{keyframes:[],lost:[{start:0,end:3}]}}]:
      [{...box,kind:kind.replace("tracked ",""),...(tracked?{tracking}:{})}];
    const project={title:"Demo",screen:"screen.mov",duration:5,segments:[{start:0,end:5,rate:1}],style:{},masks};
    const opened={...idle,phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/sample.mov"};
    let editing=false;
    const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
      [api+"status"]:()=>({body:editing?{...opened,preview:{state:"done",url:origin+"/media/preview/demo.mp4"}}:idle}),
      [api+"projects"]:{body:{projects:[{id:"sample",title:"Demo",duration:5,updatedAt:"2026-12-14T14:00:00Z"}]}},
      ["POST "+api+"open"]:()=>{editing=true;return {body:opened};},
      ["POST "+api+"preview"]:{body:{...opened,preview:{state:"running"}}},
    }});
    await app.waitFor("On this Mac"); await app.press("projects");
    await app.waitFor("open-sample"); await app.press("open-sample"); await app.wait(100);
    // An interrupted mount can leave an editor node but surface an error in the footer.
    expect(app.shows("All changes saved")).toBe(true);
    expect(app.shows("player")).toBe(true);
    expect(app.shows("guide-0")).toBe(masks.length>0);
    expect(app.shows("lost-screen")).toBe(noSamples);
    const seek=async(t:string)=>{await app.type("timecode",t);await app.submit("timecode");};
    const lost=noSamples || (tracked && kind!=="tracked highlight");
    await seek("1.5");
    expect(app.shows("lost-screen")).toBe(lost);
    expect(app.shows("guide-0")).toBe(masks.length>0 && kind!=="tracked highlight");
    if(lost) {
      const guide=app.layout("guide-0")!,plane=app.layout("mask-plane")!;
      expect([guide.width,guide.height]).toEqual([plane.width,plane.height]);
    }
    await seek("3"); expect(app.shows("guide-0")).toBe(false);
    await app.press("render-preview"); await app.waitFor("Rendered draft");
    await seek("1.5");
    expect(app.shows("mask-plane")).toBe(false);
    expect(app.shows("lost-screen")).toBe(false);
    await app.press("source"); expect(app.shows("lost-screen")).toBe(lost);
    expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([api+"open",api+"preview"]);
  });
}
