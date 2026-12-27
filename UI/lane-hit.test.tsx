import { expect, open, test } from "nsh/test";

async function openLane(id: string) {
  const app = await open("./lane-hit-fixture.tsx",{width:1130,height:685});
  const hit = (t:number) => app.press(id,{position:{x:app.layout(id)!.width*t/128, y:12}});
  return {app,hit};
}

test("caption clicks select the original overlapping cue, not its compact run, after edits and undo",async()=>{
  const {app,hit} = await openLane("captions");
  await hit(.09);
  expect(app.shows("1 / 640")).toBe(true);
  expect(app.shows("captions-selected-cue")).toBe(true);
  await hit(127.63);
  expect(app.shows("640 / 640")).toBe(true);
  expect(app.shows("captions-selected-cue")).toBe(true);
  await hit(64.25);
  expect(app.shows("321 / 640")).toBe(true);
  expect(app.shows("captions-selected-cue")).toBe(false);
  await hit(63.9);
  expect(app.shows("New cue")).toBe(true);
  expect(app.shows("captions-selected-cue")).toBe(false);
  // Cues 633 and 634 overlap. Removing the first exposes the second.
  await hit(126.53);
  expect(app.shows("634 / 640")).toBe(true);
  expect(app.shows("Cue 633")).toBe(true);
  await app.press("remove-caption");
  await hit(126.53);
  expect(app.shows("634 / 639")).toBe(true);
  expect(app.shows("Cue 634")).toBe(true);
  await app.press("undo");
  await hit(126.53);
  expect(app.shows("Cue 633")).toBe(true);
  expect(app.shows("captions-selected-cue")).toBe(true);
});

test("clip clicks preserve selection in gaps and resolve the original source clip after cut and undo",async()=>{
  const {app,hit} = await openLane("clips");
  await hit(.375);
  expect(app.shows("00:00.00 – 00:00.75")).toBe(true);
  await hit(127.375);
  expect(app.shows("02:07.00 – 02:07.75")).toBe(true);
  await hit(80.875);
  expect(app.shows("02:07.00 – 02:07.75")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await hit(96.375);
  expect(app.shows("01:36.00 – 01:36.75")).toBe(true);
  await app.press("cut");
  await hit(96.375);
  expect(app.shows("00:00.00 – 02:07.75")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await hit(97.375);
  expect(app.shows("01:37.00 – 01:37.75")).toBe(true);
  await app.press("undo");
  await hit(96.375);
  expect(app.shows("01:36.00 – 01:36.75")).toBe(true);
  expect(app.enabled("split")).toBe(true);
});

test("Web coordinate-only lanes expose named groups but keep real pointer selection",async()=>{
  const app=await open("./lane-hit-fixture.tsx",{platform:"web",width:1130,height:685});
  for(const [id,label] of [["clips","Video track"],["zooms","Zoom track"],["captions","Text track"]]) {
    expect(app.accessibility("id:"+id)?.role).toBe("group");
    expect(app.accessibility("id:"+id)?.label).toBe(label);
  }
  await app.press("clips",{position:{x:app.layout("clips")!.width*96.375/128,y:12}});
  expect(app.shows("01:36.00 – 01:36.75")).toBe(true);
  await app.press("captions",{position:{x:app.layout("captions")!.width*126.53/128,y:12}});
  expect(app.shows("Cue 633")).toBe(true);
  await app.press("captions",{position:{x:app.layout("captions")!.width*63.9/128,y:12}});
  expect(app.shows("New cue")).toBe(true);
});

test("Native fixture retains coordinate lane roles and pointer selection",async()=>{
  const app=await open("./lane-hit-fixture.tsx",{platform:"macos",width:1130,height:685});
  // This is the headless platform fixture, not an AppKit/VoiceOver test.
  expect(app.accessibility("id:clips")?.label??null).toBe(null);
  expect(app.accessibility("id:clips")?.role??null).not.toBe("group");
  await app.press("clips",{position:{x:app.layout("clips")!.width*127.375/128,y:12}});
  expect(app.shows("02:07.00 – 02:07.75")).toBe(true);
});
