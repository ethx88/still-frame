import {expect,open,test} from "nsh/test";
import {rangeSpeedContext} from "./editor";
import {buildRangeSelection} from "./range-selection.mjs";
import {bridgePort} from "./connection";
const api="http://127.0.0.1:"+bridgePort+"/api/";
test("Collapsed or wholly cut ranges never describe a numeric speed, small and indexed",()=>{
  for(const count of [4,96]) {
    const clips=Array.from({length:count},(_,i)=>({start:i*.5,end:i*.5+.25,rate:i<count/2?1:2}));
    const select=buildRangeSelection(clips);
    const collapsed=select(.125,.125);
    expect(collapsed.hasMedia).toBe(false);
    expect(collapsed.rate).toBe(1);
    for(const state of [collapsed,select(.25,.5)]) {
      expect(rangeSpeedContext(state)).toEqual({text:"No video in range",label:"No video in selected range"});
    }
    expect(rangeSpeedContext(select(0,.75))).toEqual({text:"Selected 1×",label:"Selected video speed 1×"});
    expect(rangeSpeedContext(select(0,count*.5))).toEqual({text:"Mixed speeds",label:"Mixed speeds in selected range"});
  }
});
test("Valid non-preset rates stay exact, and long decimals use a bounded visible label",()=>{
  for(const rate of [.125,1.25,16,15.999999999999998]) {
    const state=rangeSpeedContext({hasMedia:true,rate});
    expect(state.text).toBe(rate===15.999999999999998?"Custom speed":String(rate)+"× (custom)");
    expect(state.label).toBe("Selected video speed "+String(rate)+"× (not a preset)");
  }
  for(const rate of [.5,1,1.5,2,4]) expect(rangeSpeedContext({hasMedia:true,rate}).text).toBe("Selected "+rate+"×");
});
test("Range Speed context agrees with existing selected and disabled controls at minimum editor size",async()=>{
  const app=await open("./range-selection-fixture.tsx",{width:1000,height:660});
  const mark=async(t:string,id:string)=>{await app.type("timecode",t);await app.press("jump");await app.press(id);};
  const select=async(a:string,b:string)=>{await app.press("select-all");await mark(a,"mark-in");await mark(b,"mark-out");};
  const name=()=>app.accessibility("id:range-speed-state")?.name;
  const selected=(r:number)=>app.accessibility("id:speed-"+r)?.selected;
  expect(name()).toBe("Mixed speeds in selected range");
  expect(app.shows("Mixed speeds")).toBe(true);
  await select("25.25","25.5");expect(name()).toBe("No video in selected range");expect(app.enabled("speed-1")).toBe(false);
  await select("25.5","26.25");expect(name()).toBe("Selected video speed 2×");expect(selected(2)).toBe(true);
  await select("23.5","24.25");expect(name()).toBe("Mixed speeds in selected range");expect(selected(1)).toBe(false);expect(selected(2)).toBe(false);
  await app.press("speed-1");expect(name()).toBe("Selected video speed 1×");expect(selected(1)).toBe(true);
  await app.press("undo");expect(name()).toBe("Mixed speeds in selected range");expect(selected(1)).toBe(false);
  expect(app.layout("range-speed-state")?.clipped).toBe(false);
});
test("A temporarily busy valid range is still described by its own speed",async()=>{
  const project={screen:"screen.mov",duration:4,segments:[{start:0,end:1,rate:1},{start:2,end:4,rate:2}],style:{aspect:"source"}};
  const state={phase:"editing",projectId:"sample",project,sourceUrl:api.replace("/api/","/media/source/sample.mov"),
    export:{state:"idle"},preview:{state:"running"}};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{[api+"status"]:{body:state}}});
  await app.waitFor("editor");
  expect(app.enabled("speed-1")).toBe(false);expect(app.enabled("speed-2")).toBe(false);
  expect(app.accessibility("id:range-speed-state")?.name).toBe("Mixed speeds in selected range");
  expect(app.shows("Mixed speeds")).toBe(true);
});
