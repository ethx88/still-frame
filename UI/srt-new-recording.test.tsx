import {expect,open,test,type App} from "nsh/test";
import {bridgePort} from "./connection";
const api="http://127.0.0.1:"+bridgePort+"/api/";
const cue={start:1,end:3,text:"Đã lưu"};
const srt="1\n00:00:00,200 --> 00:00:00,800\nBản thử";
const discard="Discard and continue";
const srtNotice={title:"Discard unimported SRT text?",message:"Stay to review and import the SRT in Text. Continuing discards this text and leaves saved captions unchanged.",buttons:["Stay",discard]};
const cueNotice={title:"Discard unapplied caption changes?",message:"Stay to finish editing in Text. Continuing leaves saved captions unchanged. It also discards the unimported SRT text.",buttons:["Stay",discard]};
const posts=(app:App)=>app.requests().filter(r=>r.method==="POST").map(r=>[r.url.slice(api.length),JSON.parse(r.body!)]);
async function editor(opts:{saveDelay?:number;saveError?:boolean}={}) {
  let project={title:"A",duration:5,screen:"screen.mov",segments:[{start:0,end:5,rate:1}],style:{aspect:"source"},zooms:[],captions:[cue]};
  const status=()=>({phase:"editing",projectId:"A",project,previewTitleStable:true,preview:{state:"idle"},export:{state:"idle"}});
  const app=await open("./main.tsx",{platform:"web",width:1000,height:660,clock:{},network:{
    [api+"status"]:()=>({body:status()}),
    [api+"projects"]:()=>({body:{projects:[{id:"A",title:project.title,duration:5,updatedAt:"2026-12-31"}]}}),
    ["POST "+api+"open"]:()=>({body:status()}),
    ["POST "+api+"project-title"]:r=>{
      if(opts.saveError)return {status:507,body:{error:"Synthetic save failure."}};
      project={...project,title:JSON.parse(r.body!).title};
      return {delay:opts.saveDelay,body:status()};
    },
  }});
  const paste=async()=>{await app.press("tab-Text");await app.press("paste-srt");};
  const write=async(text:string)=>{await app.clear("srt-input");if(text)await app.type("srt-input",text);};
  await app.waitFor("editor");await paste();await app.press("next-caption");
  return {app,paste,write,saved:()=>project};
}
const noCapture=(app:App)=>expect(app.requests().filter(r=>[api+"sources",api+"start",api+"captions/import"].includes(r.url))).toEqual([]);

test("New recording protects an SRT-only buffer with Stay or dismissal; discard does not import",async()=>{
  const {app,paste,write,saved}=await editor();await write(srt);
  await app.press("New recording");
  expect(app.dialogs()).toMatchObject([srtNotice]);
  expect(app.value("srt-input")).toBe(srt);expect(app.value("caption-input")).toBe(cue.text);
  app.onDialog(()=>null);await app.press("New recording");
  expect(app.value("srt-input")).toBe(srt);expect(posts(app)).toEqual([]);
  app.onDialog(()=>discard);await app.press("New recording");await app.waitFor("load-sources");
  expect(saved().captions).toEqual([cue]);expect(posts(app)).toEqual([]);noCapture(app);
  await app.press("projects");await app.waitFor("open-A");await app.press("open-A");await app.waitFor("editor");await paste();
  expect(app.value("srt-input")).toBe("");expect(saved().captions).toEqual([cue]);expect(posts(app)).toEqual([["open",{id:"A"}]]);
});
test("New recording combines the cue-first warning and unimported SRT; clean whitespace keeps old path",async()=>{
  const {app,write,saved}=await editor();await write(srt);
  await app.type("caption-input"," thêm");await app.press("New recording");
  expect(app.dialogs()).toMatchObject([cueNotice]);expect(app.value("srt-input")).toBe(srt);expect(app.value("caption-input")).toBe(cue.text+" thêm");
  await app.clear("caption-input");await app.type("caption-input"," "+cue.text+" ");await write("  \n ");
  await app.press("New recording");await app.waitFor("load-sources");expect(app.dialogs().length).toBe(1);
  expect(saved().captions).toEqual([cue]);expect(posts(app)).toEqual([]);noCapture(app);
});
test("New recording checks late SRT only after the real title save; duplicate work does not leave",async()=>{
  const {app,write,saved}=await editor({saveDelay:650});
  await app.type("project-title"," revision");await app.press("New recording");await app.waitFor("Preparing recorder…");
  expect(app.enabled("New recording")).toBe(false);await app.keyboard.press("mod+o");await write(srt);await app.wait(700);
  expect(app.dialogs()).toMatchObject([srtNotice]);expect(app.value("srt-input")).toBe(srt);expect(app.value("caption-input")).toBe(cue.text);
  expect(saved().title).toBe("A revision");expect(posts(app)).toEqual([["project-title",{projectId:"A",title:"A revision"}]]);noCapture(app);
  app.onDialog(()=>discard);await app.press("New recording");await app.waitFor("load-sources");
  expect(posts(app)).toEqual([["project-title",{projectId:"A",title:"A revision"}]]);noCapture(app);
});
test("New recording save failure keeps both input buffers and does not prompt or retry",async()=>{
  const {app,write,saved}=await editor({saveError:true});await write(srt);
  await app.type("caption-input"," thêm");await app.type("project-title"," revision");await app.press("New recording");
  await app.waitFor("Synthetic save failure.");await app.wait(1300);
  expect(app.dialogs()).toEqual([]);expect(app.value("srt-input")).toBe(srt);expect(app.value("caption-input")).toBe(cue.text+" thêm");
  expect(app.value("project-title")).toBe("A revision");expect(app.enabled("save")).toBe(true);expect(saved().title).toBe("A");
  expect(saved().captions).toEqual([cue]);expect(posts(app)).toEqual([["project-title",{projectId:"A",title:"A revision"}]]);noCapture(app);
});
