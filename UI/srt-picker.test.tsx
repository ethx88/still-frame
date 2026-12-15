import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";
import { decodeSelectedSrt, SRT_PICK_BYTES, SrtFileError } from "./srt-picker";
const api="http://127.0.0.1:"+bridgePort+"/api/";
const two="1\r\n00:00:00,200 --> 00:00:00,800\r\nLá non café 🌿\r\n\r\n2\r\n00:00:03,100 --> 00:00:04,350\r\nKhung thứ hai 🎬\r\n";
const file=(data:Uint8Array=new TextEncoder().encode("\ufeff"+two), name="Demo.SRT")=>({name,type:"application/x-subrip",data});
const cue={start:1,end:1.5,text:"Saved cue"};
const imported=[{start:.2,end:.8,text:"Lá non café 🌿"},{start:3.1,end:4.35,text:"Khung thứ hai 🎬"}];
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST");
async function editor(platform:"web"|"macos"="web") {
  let project={duration:5,screen:"screen.mov",segments:[{start:0,end:1.2,rate:1},{start:2,end:5,rate:2}],
    style:{},zooms:[],captions:[cue]};
  const state=()=>({phase:"editing",projectId:"demo",preview:{state:"idle"},export:{state:"idle"},project});
  const app=await open("./main.tsx",{platform,width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:state()}),
    ["POST "+api+"captions/import"]:r=>{
      expect(JSON.parse(r.body!)).toEqual({srt:two});
      project={...project,captions:imported};
      return {body:state()};
    }
  }});
  await app.waitFor("editor");
  await app.press("tab-Text");
  return app;
}

test("Choose SRT stages UTF-8 only; cancel or confirm existing Replace",async()=>{
  const app=await editor();
  await app.press("next-caption");
  await app.clear("caption-input"); await app.type("caption-input","New cue draft");
  app.onPick(()=>[file()]);
  await app.press("choose-srt");
  await app.waitFor("File loaded. Review it before importing.");
  expect(app.picks()).toMatchObject([{kind:"files",multiple:false,limit:1,maxSize:SRT_PICK_BYTES,
    filters:[{name:"SubRip subtitles",extensions:["srt"]}]}]);
  expect(app.value("srt-input")).toBe(two);
  expect(app.value("caption-input")).toBe("New cue draft");
  expect(app.enabled("choose-srt")).toBe(false);
  expect(app.dialogs()).toEqual([]);
  expect(posts(app)).toEqual([]);
  app.onDialog(()=>"Cancel");
  await app.press("import-srt");
  expect(app.dialogs()).toMatchObject([{title:"Replace captions?"}]);
  expect(posts(app)).toEqual([]);
  expect(app.value("srt-input")).toBe(two);
  expect(app.value("caption-input")).toBe("New cue draft");
  app.onDialog(()=>"Replace");
  await app.press("import-srt");
  await app.waitFor("Captions imported.");
  expect(posts(app).map(x=>x.url)).toEqual([api+"captions/import"]);
  expect(app.shows("2 cues")).toBe(true);
});

test("Cancel, invalid encoding and over-cap leave the cue draft and Paste unchanged",async()=>{
  const app=await editor();
  await app.press("paste-srt");
  await app.type("caption-input","Keep current cue draft");
  const samples=[
    [null,null],
    [[file(new Uint8Array([0xc0,0xaf]))],"Choose an SRT file saved as UTF-8."],
    [[file(new Uint8Array(SRT_PICK_BYTES+1).fill(65))],"The SRT file exceeds 256 KiB."],
    [[file(undefined,"subtitles.txt")],"Choose a file ending in .srt."]
  ] as const;
  for(const [choice,warning] of samples) {
    app.onPick(()=>choice===null ? null : [...choice]);
    await app.press("choose-srt");
    if(warning) await app.waitFor(warning);
    expect(app.value("srt-input")).toBe("");
    expect(app.value("caption-input")).toBe("Keep current cue draft");
    expect(posts(app)).toEqual([]);
  }
  await app.type("srt-input","Draft from paste");
  expect(app.enabled("choose-srt")).toBe(false);
  expect(app.value("srt-input")).toBe("Draft from paste");
  expect(app.enabled("import-srt")).toBe(true);
});

test("Native-platform headless fixture has Paste SRT but no Choose SRT",async()=>{
  const app=await editor("macos");
  expect(app.count("choose-srt")).toBe(0);
  await app.press("paste-srt");
  expect(app.value("srt-input")).toBe("");
  expect(app.picks()).toEqual([]);
});

test("SRT picker validates singleton metadata and inclusive byte budget before reading",async()=>{
  let reads=0;
  const wrap=(size:number)=>({name:"Fixture.srt",status:"read",size,file:{size,arrayBuffer:async()=>{
    ++reads;
    return new Uint8Array(size).fill(65).buffer;
  }}});
  expect(await decodeSelectedSrt([])).toBe(null);
  for(const bad of [[wrap(57),wrap(57)],[wrap(SRT_PICK_BYTES+1)],[{...wrap(57),size:-1}]]) {
    expect(await decodeSelectedSrt(bad).then(()=>false,e=>e instanceof SrtFileError)).toBe(true);
    expect(reads).toBe(0);
  }
  expect((await decodeSelectedSrt([wrap(SRT_PICK_BYTES)]))?.length).toBe(SRT_PICK_BYTES);
  expect(reads).toBe(1);
  expect(SRT_PICK_BYTES<2_000_000 && SRT_PICK_BYTES*6+10<8_000_000).toBe(true);
});
