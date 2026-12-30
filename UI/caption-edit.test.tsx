import { expect, open, test, type App } from "nsh/test";
import { bridgePort } from "./connection";

const origin = "http://127.0.0.1:" + bridgePort, api = origin + "/api/";
const cues = [{start:1, end:3.5, text:"Mốc ban đầu"}, {start:4, end:4.75, text:"Đoạn khác"}];
const edit = "Mốc đã sửa";
const small = {width:1000, height:660};
const saves = (app:App) => app.requests().filter(r => r.url === api+"project")
  .map(r => JSON.parse(r.body!).project.captions);

const updateNote = "Caption not applied. Use Text → Update cue.";
const addNote = "Caption not applied. Use Text → Add cue.";
const deleteNote = "Clearing text doesn’t remove the cue. Use Text → Delete.";
const hasNote = (app:App, note:string) => app.texts().some(line => line.includes(note));

async function editor(failPreview = false) {
  const state = {phase:"editing", projectId:"demo", sourceUrl:origin+"/media/source/demo.mov", export:{state:"idle"}};
  let project = {duration:5, screen:"screen.mov", segments:[{start:0,end:5,rate:1}],
    captions:cues, zooms:[], style:{aspect:"source"}};
  let draft = false;
  const status = () => ({...state, project, preview:draft ?
    (failPreview ? {state:"error", message:"Preview failed."} : {state:"done", url:origin+"/media/preview/demo.mp4"}) : {state:"idle"}});
  const app = await open("./main.tsx", {...small, platform:"linux", clock:{}, network:{
    [api+"status"]:() => ({body:status()}),
    ["POST "+api+"captions/export"]:() => ({body:{path:"/Movies/Example.srt"}}),
    ["POST "+api+"preview"]:() => {
      draft=true; return {body:{...state, project, preview:{state:"running"}}};
    },
    ["POST "+api+"project"]:req => {
      project=JSON.parse(req.body!).project; draft=false; return {body:status()};
    }
  }});
  await app.waitFor("editor");
  const seek = (t:number) => app.press("captions",{position:{x:app.layout("captions")!.width*t/5,y:12}});
  return {app,seek};
}

for (const draft of [false,true]) {
  test((draft ? "Draft" : "Source")+": seeking in the same cue keeps pending text until Update", async () => {
    const {app,seek} = await editor();
    if (draft) { await app.press("render-preview"); await app.waitFor("Edited preview ready."); }
    await seek(1.25);
    await app.clear("caption-input"); await app.type("caption-input",edit);
    await seek(2.75); await app.wait(1400);
    expect(app.shows("00:02.75 / 00:05.00")).toBe(true);
    expect(app.shows("1 / 2")).toBe(true);
    expect(app.value("caption-input")).toBe(edit);
    expect(app.shows("Rendered draft")).toBe(draft);
    expect(hasNote(app,updateNote)).toBe(true);
    expect(app.enabled("save")).toBe(false);
    expect(app.enabled("undo")).toBe(false);
    expect(saves(app)).toEqual([]);
    await app.press("save-caption"); await app.waitFor("Project saved.");
    expect(saves(app)).toEqual([[{...cues[0],text:edit},cues[1]]]);
    expect(hasNote(app,updateNote)).toBe(false);
    await app.press("undo"); await seek(1.25);
    expect(app.value("caption-input")).toBe(cues[0].text);
  });
}

test("New cue: seeking in an empty gap keeps input; Add alone inserts the marked range", async () => {
  const {app,seek} = await editor();
  await seek(3.75); await app.press("mark-in");
  await app.type("caption-input",edit); await seek(3.875); await app.press("mark-out");
  await app.wait(1400);
  expect(app.shows("New cue")).toBe(true);
  expect(hasNote(app,addNote)).toBe(true);
  expect(app.value("caption-input")).toBe(edit);
  expect(saves(app)).toEqual([]);
  await app.press("save-caption"); await app.waitFor("Project saved.");
  expect(saves(app)).toEqual([[cues[0],{start:3.75,end:3.875,text:edit},cues[1]]]);
  expect(app.shows("2 / 3")).toBe(true);
  expect(hasNote(app,addNote)).toBe(false);
});

test("An intentional blank survives a seek; changing selection loads the new cue only", async () => {
  const {app,seek} = await editor();
  await seek(1.25); await app.clear("caption-input"); await seek(2);
  expect(app.value("caption-input")).toBe("");
  expect(app.enabled("save-caption")).toBe(false);
  expect(hasNote(app,deleteNote)).toBe(true);
  await app.type("caption-input",edit); await seek(4.25);
  expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay","Discard and switch"]}]);
  expect(app.value("caption-input")).toBe(edit);
  expect(app.shows("1 / 2")).toBe(true);
  app.onDialog(()=>"Discard and switch"); await seek(4.25);
  expect(app.value("caption-input")).toBe(cues[1].text);
  expect(app.shows("All changes saved")).toBe(true);
  await app.press("prev-caption");
  expect(app.value("caption-input")).toBe(cues[0].text);
  await app.press("new-caption");
  expect(app.value("caption-input")).toBe("");
  await app.wait(1400); expect(saves(app)).toEqual([]);
});

test("Dense overlapping cues: the first matching source cue keeps the edit, not the entire lane", async () => {
  const app = await open("./lane-hit-fixture.tsx",small);
  const seek = (t:number) => app.press("captions",{position:{x:app.layout("captions")!.width*t/128,y:12}});
  await seek(64.25); await app.clear("caption-input"); await app.type("caption-input",edit);
  await seek(64.6);
  expect(app.shows("321 / 640")).toBe(true);
  expect(app.value("caption-input")).toBe(edit);
  await seek(65.05);
  expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay","Discard and switch"]}]);
  expect(app.shows("321 / 640")).toBe(true);
  expect(app.value("caption-input")).toBe(edit);
  app.onDialog(()=>"Discard and switch"); await seek(65.05);
  expect(app.value("caption-input")).toBe("Cue 325");
});

test("Caption notice follows pending text across tabs, not trimmed originals or blank new cues", async () => {
  const {app,seek} = await editor();
  await seek(1.25);
  expect(app.shows("All changes saved")).toBe(true);
  await app.clear("caption-input"); await app.type("caption-input",edit);
  await app.press("tab-Frame");
  expect(hasNote(app,updateNote)).toBe(true);
  expect(app.shows("All changes saved")).toBe(false);
  await app.press("tab-Text");
  expect(app.value("caption-input")).toBe(edit);
  await app.clear("caption-input"); await app.type("caption-input","  "+cues[0].text+"  ");
  expect(app.shows("All changes saved")).toBe(true);
  await app.press("new-caption"); await app.type("caption-input","   ");
  expect(app.shows("All changes saved")).toBe(true);
  await app.wait(1400);
  expect(saves(app)).toEqual([]);
  expect(app.enabled("undo")).toBe(false);
});

test("Blanking an existing cue explains Delete; only a real Delete removes it", async () => {
  const {app,seek} = await editor();
  await seek(1.25); await app.clear("caption-input"); await app.type("caption-input","   ");
  await app.wait(1400);
  expect(hasNote(app,deleteNote)).toBe(true);
  expect(app.enabled("save")).toBe(false);
  expect(saves(app)).toEqual([]);
  await app.press("remove-caption"); await app.waitFor("Project saved.");
  expect(hasNote(app,deleteNote)).toBe(false);
  expect(saves(app)).toEqual([[cues[1]]]);
  await app.press("undo"); await seek(1.25);
  expect(app.value("caption-input")).toBe(cues[0].text);
});

test("Caption notices yield to a running preview and its error without clearing the draft", async () => {
  const {app,seek} = await editor(true);
  await seek(3.75); await app.type("caption-input",edit);
  expect(hasNote(app,addNote)).toBe(true);
  await app.press("render-preview"); await app.waitFor("Rendering preview…");
  expect(hasNote(app,addNote)).toBe(false);
  await app.waitFor("Preview failed.");
  expect(hasNote(app,addNote)).toBe(false);
  expect(app.value("caption-input")).toBe(edit);
  expect(saves(app)).toEqual([]);
});

test("A completed subtitle export keeps its path and copy action beside local caption hints", async () => {
  const {app,seek} = await editor();
  await seek(1.25);
  await app.press("export-srt"); await app.waitFor("Copy path");
  await app.clear("caption-input"); await app.type("caption-input",edit);
  await app.wait(1400);
  expect(hasNote(app,updateNote)).toBe(true);
  expect(hasNote(app,"/Movies/Example.srt")).toBe(true);
  await app.press("Copy path");
  expect(app.clipboard()).toBe("/Movies/Example.srt");
  expect(hasNote(app,updateNote)).toBe(true);
  expect(hasNote(app,"Path copied")).toBe(true);
  await app.clear("caption-input");
  expect(hasNote(app,deleteNote)).toBe(true);
  await seek(4.25);
  expect(app.dialogs()).toMatchObject([{title:"Discard unapplied caption changes?",buttons:["Stay","Discard and switch"]}]);
  expect(app.value("caption-input")).toBe("");
  expect(hasNote(app,deleteNote)).toBe(true);
  expect(hasNote(app,"/Movies/Example.srt")).toBe(true);
  app.onDialog(()=>"Discard and switch"); await seek(4.25);
  expect(hasNote(app,deleteNote)).toBe(false);
  expect(hasNote(app,"/Movies/Example.srt")).toBe(true);
  expect(saves(app)).toEqual([]);
});
