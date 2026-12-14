import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
for (const cuts of [96,512]) for (const [count,span] of [[48,1.5],[500,1.5],[1000,1.5],[1000,2]]) {
  test("Text navigation, "+cuts+" cuts, "+count+" cues of "+span+"s",async()=>{
    const segments=Array.from({length:cuts},(_,i)=>({start:i*2000/cuts,end:(i+1)*2000/cuts,rate:1}));
    const captions=Array.from({length:count},(_,i)=>({start:i*2,end:i*2+span,text:"Câu thử "+(i+1)}));
    const project={duration:2000,screen:"screen.mov",segments,captions,style:{aspect:"source"},zooms:[]};
    const state={phase:"editing",projectId:"sample",project,sourceUrl:origin+"/media/source/demo.mov",
      export:{state:"idle"},preview:{state:"idle"}};
    const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
      [api+"status"]:{body:state,delay:30},
    }});
    await app.waitFor("editor");
    const before=app.requests().length;
    const grouped=count===1000 && span===2;
    const check=(n:number)=>{
      expect(app.shows(n+" / "+count)).toBe(true);
      expect(app.value("caption-input")).toBe("Câu thử "+n);
      expect(app.shows("captions-selected-cue")).toBe(grouped);
    };
    await app.press("tab-Text");
    expect(app.shows("New cue")).toBe(true);
    await app.press("next-caption"); check(1);
    await app.press("next-caption"); check(2);
    // tests/check-caption-updates.py measures switches between interior cues.
    for (const n of [3,2]) {
      console.log("CUE-BEGIN",cuts,count,span,n);
      await app.press(n===3 ? "next-caption" : "prev-caption");
      console.log("CUE-END");
      check(n);
      expect(app.shows((n===3?"00:04.00":"00:02.00")+" / 33:20.00")).toBe(true);
    }
    await app.press("tab-Frame");
    await app.press("tab-Text"); check(2);
    await app.press("new-caption");
    expect(app.shows("New cue")).toBe(true);
    expect(app.value("caption-input")).toBe("");
    expect(app.shows("captions-selected-cue")).toBe(false);
    await app.press("next-caption"); check(1);
    await app.wait(1200);
    expect(app.requests().length).toBe(before);
    expect(app.enabled("undo")).toBe(false);
  });
}

