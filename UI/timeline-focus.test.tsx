import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const clips=Array.from({length:96},(_,i)=>({start:i*4/10,end:(i*4+2)/10,rate:1}));
async function editor(platform:"linux"|"macos"="linux",delay=0) {
  const src={phase:"editing",projectId:"synthetic",sourceUrl:origin+"/media/source/sample.mov",preview:{state:"idle"},export:{state:"idle"}};
  const scene={duration:38.4,segments:clips,screen:"screen.mov",style:{aspect:"source"},captions:[],zooms:[]};
  const app=await open("./main.tsx",{platform,width:1000,height:660,clock:{},network:{
    [api+"status"]:{body:{...src,project:scene}},
    ["POST "+api+"project"]:req=>({delay,body:{...src,project:JSON.parse(req.body!).project}})
  }});
  await app.waitFor("editor");
  return app;
}

const saves=(app:App)=>app.requests().filter(r=>r.url===api+"project").map(r=>JSON.parse(r.body!).project.segments);
// Start at the timecode, then Tab through the enabled controls (disabled actions are skipped).
async function go(app:App,tabs:number) {
  await app.type("timecode","20.5");await app.submit("timecode");await app.clear("timecode");
  expect(app.shows("00:20.50 / 00:38.40")).toBe(true);
  for(let i=0;i<tabs;i++)await app.keyboard.press("tab");
}
async function saved(app:App) {
  await app.waitFor("Project saved.");
  expect(app.value("timecode")).toBe("");
  expect(app.shows("00:20.50 / 00:38.40")).toBe(true);
}


const split=[...clips.slice(0,51),{...clips[51],end:20.5},{...clips[51],start:20.5},...clips.slice(52)];
const cut=[...split.slice(0,52),...split.slice(53)];
for(const mod of ["ctrl","meta"]) {
  test("Keyboard Split keeps timeline undo and redo ("+mod+", 96 clips)",async()=>{
    const app=await editor();
    await go(app,13);await app.keyboard.press("enter");
    expect(app.enabled("split")).toBe(false);
    await saved(app);
    expect(saves(app)).toEqual([split]);
    await app.keyboard.press(mod+"+z");
    expect(app.enabled("redo")).toBe(true);
    await saved(app);
    expect(saves(app)).toEqual([split,clips]);
    await app.keyboard.press(mod+"+shift+z");
    await saved(app);
    expect(saves(app)).toEqual([split,clips,split]);
  });
}

test("Cut and last Undo/Redo return focus only after disabling themselves",async()=>{
  const app=await editor();
  await go(app,13);await app.keyboard.press("enter");await saved(app);
  await go(app,15);await app.keyboard.press("space");await saved(app);
  expect(app.enabled("cut")).toBe(false);
  expect(app.shows("Play")).toBe(true);
  await app.keyboard.press("ctrl+z");await saved(app);
  await go(app,1);await app.keyboard.press("enter");await saved(app); // last Undo
  expect(app.enabled("undo")).toBe(false);
  await app.keyboard.press("ctrl+shift+z");await saved(app);
  await app.keyboard.press("ctrl+z");await saved(app);
  await go(app,1);await app.keyboard.press("enter"); // first Redo stays enabled and focused
  expect(app.enabled("redo")).toBe(true);
  await app.keyboard.press("enter");await saved(app); // last Redo
  expect(app.enabled("redo")).toBe(false);
  await app.keyboard.press("ctrl+z");await saved(app);
  // Two rapid button presses share the same debounced save.
  expect(saves(app)).toEqual([split,cut,split,clips,split,clips,cut,split]);
});

test("Pointer, timecode, empty history and a pending save do not take timeline undo",async()=>{
  const app=await editor("linux",650);
  await go(app,2);await app.keyboard.press("ctrl+z");await app.wait(1800);
  expect(saves(app).length).toBe(0);
  await go(app,0);await app.press("split");await saved(app);
  await app.keyboard.press("ctrl+z");
  expect(app.enabled("undo")).toBe(true);
  await app.type("timecode","17");await app.keyboard.press("ctrl+z");
  expect(app.enabled("undo")).toBe(true);
  await app.clear("timecode");await go(app,1);await app.keyboard.press("enter");
  await app.wait(1200);
  expect(app.enabled("redo")).toBe(false);
  await app.keyboard.press("ctrl+shift+z");await saved(app);
  expect(app.enabled("redo")).toBe(true);
  expect(saves(app)).toEqual([split,clips]);
  await app.keyboard.press("ctrl+shift+z");await saved(app);
  expect(saves(app)).toEqual([split,clips,split]);
});

test("macos fixture: Tab twice after Split reaches Prev cut from the player",async()=>{
  const app=await editor("macos");
  await go(app,13);await app.keyboard.press("enter");await saved(app);
  await app.keyboard.press("tab"); // canvas
  await app.keyboard.press("tab");await app.keyboard.press("enter"); // Prev cut
  expect(app.shows("00:20.40 / 00:38.40")).toBe(true);
  await app.wait(1400);
  expect(saves(app)).toEqual([split]);
});

