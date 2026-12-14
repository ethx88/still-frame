import {expect,open,test} from "nsh/test";
const count=3000;
test("headless seek between source cues in both directions",async()=>{
 const app=await open("./dense-caption-lane-fixture.tsx",{width:1130,height:685});
 for(const f of [.5,.998,.7,.41,.2,.999,.002,.197,.47,.15,.81,.22]){
  const i=Math.floor(f*(count-1));
  await app.type("timecode",String(i*.5+.25)); await app.press("jump");
  expect(app.shows("Cue "+i)).toBe(true);
 }
 const lane=app.layout("captions");
 const t=801.25;
 await app.press("captions",{position:{x:lane!.width*t/(count/2+.5),y:12}});
 expect(app.shows("1603 / 3000")).toBe(true);
 expect(app.shows("captions-selected-cue")).toBe(true);
 expect(app.shows("Cue 1602")).toBe(true);
 await app.press("remove-caption");
 expect(app.shows("Cue 1602")).toBe(false);
});
