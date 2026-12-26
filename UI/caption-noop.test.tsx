import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";

const origin="http://127.0.0.1:"+bridgePort, api=origin+"/api/";
const cues=[
  {start:.25,end:.875,text:"Cue A"},
  {start:1.5,end:2.125,text:"Cue B"},
  {start:1.5,end:2.25,text:"Equal-start cue"},
];
type Cue=typeof cues[number] & {legacy?:string};

async function setup(platform:"web"|"linux",captions:Cue[]=cues){
  let project={title:"Caption",screen:"screen.mov",duration:4,
    segments:[{start:0,end:4,rate:1}],zooms:[],style:{aspect:"source"},captions};
  let draft=false;
  const source={phase:"editing",projectId:"sample",sourceUrl:origin+"/media/source/sample.mov",export:{state:"idle"}};
  const status=()=>({...source,project,preview:draft?
    {state:"done",url:origin+"/media/preview/sample.mp4"}:{state:"idle"}});
  const app=await open("./main.tsx",{platform,width:1180,height:780,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    ["POST "+api+"preview"]:()=>{draft=true;return {body:{...source,project,preview:{state:"running"}}};},
    ["POST "+api+"project"]:req=>{
      const next=JSON.parse(req.body!).project;
      if(JSON.stringify(next)!==JSON.stringify(project))draft=false;
      project=next;return {body:status()};
    }
  }});
  await app.waitFor("editor");
  await app.press("render-preview");await app.waitFor("Rendered draft");
  await app.press("tab-Text");await app.press("next-caption");
  return app;
}

const saves=(app:App)=>app.requests().filter(r=>r.method==="POST"&&r.url===api+"project")
  .map(r=>JSON.parse(r.body!).project.captions);
const seek=async(app:App,time:string)=>{await app.type("timecode",time);await app.submit("timecode");};
const noEdit=(app:App,playing:boolean,text:string)=> {
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.shows(playing?"Pause":"Play")).toBe(true);
  expect(app.enabled("draft")).toBe(true);
  expect(app.enabled("save")).toBe(false);
  expect(app.enabled("undo")).toBe(false);
  expect(app.value("caption-input")).toBe(text);
  expect(saves(app)).toEqual([]);
};

for(const platform of ["web","linux"] as const)
  test("Reapply exact and trim-equivalent selected cues without save, seek, pause or changing Draft ("+platform+")",async()=>{
    const app=await setup(platform);
    await seek(app,"0.5");
    await app.press("save-caption");await app.wait(1500);
    noEdit(app,false,cues[0].text);
    expect(app.shows("00:00.50 / 00:04.00")).toBe(true);
    await app.press("next-caption");
    await seek(app,"1.625");
    await app.clear("caption-input");await app.type("caption-input","  Cue B  ");
    await app.press("play");
    await app.press("save-caption");await app.wait(1500);
    noEdit(app,true,cues[1].text);
    expect(app.shows("2 / 3")).toBe(true);
    await app.press("save-caption");await app.wait(1500);
    noEdit(app,true,cues[1].text);
  });

test("Text-only and range-only changes remain real edits with exact Undo",async()=>{
  const app=await setup("web");
  await app.clear("caption-input");await app.type("caption-input","Renamed");
  await app.press("save-caption");await app.waitFor("Project saved.");
  const changed=[{...cues[0],text:"Renamed"},cues[1],cues[2]];
  expect(saves(app)).toEqual([changed]);
  expect(app.shows("Source · frame guide")).toBe(true);
  await app.press("undo");await app.wait(1500);
  expect(saves(app)).toEqual([changed,cues]);
  await app.press("tab-Text");await app.press("next-caption");
  await seek(app,"0.375");await app.press("mark-in");
  await app.press("save-caption");await app.waitFor("Project saved.");
  const range=[{...cues[0],start:.375},cues[1],cues[2]];
  expect(saves(app)).toEqual([changed,cues,range]);
  await app.press("undo");await app.wait(1500);
  expect(saves(app)).toEqual([changed,cues,range,cues]);
});

test("Add an identical cue is an intentional insert, preserving equal-start order",async()=>{
  const app=await setup("linux");
  await app.press("new-caption");await app.type("caption-input",cues[0].text);
  await app.press("save-caption");await app.waitFor("Project saved.");
  expect(saves(app)).toEqual([[cues[0],cues[0],cues[1],cues[2]]]);
  expect(app.shows("2 / 4")).toBe(true);
  await app.press("undo");await app.wait(1500);
  expect(saves(app)).toEqual([[cues[0],cues[0],cues[1],cues[2]],cues]);
});

for(const {name,legacy,canonical} of [
  {name:"unsorted",legacy:[cues[1],cues[0],cues[2]],canonical:cues},
  {name:"stored whitespace",legacy:[{...cues[0],text:"  Cue A  "},cues[1],cues[2]],canonical:cues},
  {name:"extra persisted field",legacy:[{...cues[0],legacy:"keep previous replacement contract"},cues[1],cues[2]],canonical:cues},
]){
  test("Existing legacy replacement behavior for "+name+" is not suppressed",async()=>{
    const app=await setup("linux",legacy);
    await app.press("save-caption");await app.waitFor("Project saved.");
    expect(saves(app)).toEqual([canonical]);
    expect(app.shows("Source · frame guide")).toBe(true);
    await app.press("undo");await app.wait(1500);
    expect(saves(app)).toEqual([canonical,legacy]);
  });
}

test("Exact cue Update in Source is also inert while retaining the confirmed Draft",async()=>{
  const app=await setup("web");
  await app.press("source");await seek(app,"0.625");
  await app.press("play");
  await app.press("save-caption");await app.wait(1500);
  expect(app.shows("Source · frame guide")).toBe(true);
  expect(app.shows("Pause")).toBe(true);
  expect(app.shows("00:00.62 / 00:04.00")).toBe(true);
  expect(app.enabled("draft")).toBe(true);
  expect(app.enabled("undo")).toBe(false);
  expect(saves(app)).toEqual([]);
});
