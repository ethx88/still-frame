import { expect, open, test } from "nsh/test";

const opts = { width: 1130, height: 685 };
const fixture = "./editor-fixture.tsx";

test("editor: non-destructive range, speed, undo / redo and exports", async () => {
  const app = await open(fixture, opts);
  expect(app.shows("editor")).toBe(true);
  await app.press("speed-2");
  expect(app.texts()).toContain("Export  00:06.00");
  await app.press("undo");
  expect(app.texts()).toContain("Export  00:12.00");
  await app.press("redo");
  expect(app.texts()).toContain("Export  00:06.00");
  await app.press("clips");
  await app.press("mark-out");
  await app.press("cut");
  expect(app.texts()).toContain("Export  00:03.00");
  await app.press("undo");
  await app.press("trim");
  expect(app.texts()).toContain("Export  00:03.00");
  await app.press("export-mp4");
  expect(app.texts()).toContain("Export: mp4");
  await app.press("export-gif");
  expect(app.texts()).toContain("Export: gif");
});

test("editor: focus and edits use source coordinates", async () => {
  const app = await open(fixture, opts);
  await app.press("clips");
  await app.press("split");
  expect(app.texts().join(" ")).toContain("2 clips 1 zooms");
  await app.press("tab-Zoom");
  await app.press("add-zoom");
  expect(app.texts().join(" ")).toContain("2 clips 2 zooms");
  await app.press("focus-canvas", { position: { x: 9, y: 9 } });
  await app.press("zoom-scale-plus");
  expect(app.texts()).toContain("2×");
  await app.press("auto-zoom");
  expect(app.texts().join(" ")).toContain("2 clips 1 zooms");
  await app.press("undo");
  expect(app.texts().join(" ")).toContain("2 clips 2 zooms");
});

test("editor: captions and SRT commands", async () => {
  const app = await open(fixture, opts);
  await app.press("tab-Text");
  await app.press("transcribe");
  expect(app.texts()).toContain("Transcribe");
  await app.type("caption-input", "Xin chào Việt Nam");
  await app.press("save-caption");
  expect(app.texts()).toContain("Xin chào Việt Nam");
  await app.press("export-srt");
  expect(app.texts()).toContain("Export: srt");
  await app.press("paste-srt");
  await app.type("srt-input", "Cue");
  await app.press("import-srt");
  expect(app.texts()).toContain("Import: Cue");
  await app.press("captions");
  await app.press("remove-caption");
  expect(app.texts().join(" ")).toContain("0 cues");
});

test("editor: local frame changes, mix and draft switching", async () => {
  const app = await open(fixture, opts);
  await app.press("id:aspect-9:16");
  await app.press("swatch-256463");
  await app.press("padding-plus");
  expect(app.texts().join(" ")).toContain("9:16 #256463 0.09");
  await app.press("tab-Mix");
  await app.press("cam-top-left");
  await app.press("mic-minus");
  expect(app.texts().join(" ")).toContain("top-left 0.95");
  await app.press("render-preview");
  expect(app.texts()).toContain("Rendered draft");
  await app.press("source");
  expect(app.texts()).toContain("Source · frame guide");
  await app.press("draft");
  await app.press("mic-plus");
  expect(app.texts()).toContain("Source · frame guide");
  expect(app.enabled("draft")).toBe(false);
});

test("editor: typed timecodes use the active source or draft clock", async () => {
  const app = await open(fixture, { width: 1000, height: 595 });
  await app.type("timecode", "00:02.25");
  await app.press("jump");
  expect(app.texts()).toContain("00:02.25 / 00:12.00");
  await app.press("speed-2");
  await app.press("render-preview");
  await app.type("timecode", "4.5");
  await app.submit("timecode");
  expect(app.texts()).toContain("00:04.50 / 00:06.00");
  await app.press("forward");
  expect(app.texts()).toContain("00:05.50 / 00:06.00");
  await app.press("back");
  await app.press("source");
  expect(app.texts()).toContain("00:09.00 / 00:12.00");
});

function snapshot(app: Awaited<ReturnType<typeof open>>) {
  return JSON.parse(app.accessibility("fixture-state")!.label!);
}

test("editor: timed source masks accept reverse drags and commit once on release", async () => {
  const app = await open(fixture, opts);
  await app.press("clips");
  await app.press("mark-in");
  await app.press("tab-Mask");
  const {width:w,height:h}=app.layout("mask-plane")!;
  await app.touch([{ id:1, actions:[
    {type:"down",target:"mask-plane",position:{x:w*.75,y:h*.75}},
    {type:"move",position:{x:w*.6,y:h*.6}},
    {type:"move",position:{x:w*.4,y:h*.45}},
    {type:"move",position:{x:w*.25,y:h*.25}}, {type:"up"},
  ]}]);
  const saved = snapshot(app), m=saved.project.masks[0];
  expect(saved.revision).toBe(1);
  expect(m.kind).toBe("solid");
  expect(m.start).toBe(6); expect(m.end).toBe(12);
  expect(Math.abs(m.x-.25) < .001 && Math.abs(m.y-.25) < .001).toBe(true);
  expect(Math.abs(m.width-.5) < .001 && Math.abs(m.height-.5) < .001).toBe(true);
  expect(app.shows("guide-0")).toBe(true);
  await app.press("back");
  expect(app.shows("guide-0")).toBe(false);
  await app.press("undo");
  expect(snapshot(app).project.masks.length).toBe(0);
  await app.press("redo");
  expect(snapshot(app).project.masks.length).toBe(1);
  await app.press("render-preview");
  expect(app.shows("mask-plane")).toBe(false);
});

test("editor: typed boxes reject overflow; blur, highlight and removal are reversible", async () => {
  const app = await open(fixture, opts);
  await app.press("tab-Mask");
  await app.press("mask-blur");
  await app.clear("mask-field-0"); await app.type("mask-field-0","88");
  expect(app.enabled("save-mask")).toBe(false);
  expect(app.enabled("export-mp4")).toBe(false);
  expect(app.enabled("render-preview")).toBe(false);
  await app.clear("mask-field-2"); await app.type("mask-field-2","12");
  await app.press("mask-strength-plus");
  await app.press("save-mask");
  expect(app.enabled("export-mp4")).toBe(true);
  expect(snapshot(app).project.masks[0]).toMatchObject({kind:"blur",x:.88,width:.12,strength:.75});
  await app.press("mask-highlight");
  await app.clear("mask-color"); await app.type("mask-color","#03acfe");
  await app.press("save-mask");
  expect(snapshot(app).project.masks[0]).toMatchObject({kind:"highlight",color:"#03ACFE"});
  await app.press("remove-mask");
  expect(snapshot(app).project.masks.length).toBe(0);
  await app.press("undo");
  expect(snapshot(app).project.masks[0].kind).toBe("highlight");
});

test("editor: styling, camera and audio edits become project fields", async () => {
  const app = await open(fixture, {width:1300,height:1350});
  await app.press("shadow");
  await app.press("gradient");
  await app.press("frame-border-plus");
  await app.press("filter-mono");
  await app.type("click-color","#10A9BC");
  await app.press("click-color-apply");
  expect(snapshot(app).project.style).toMatchObject({shadow:false,backgroundGradient:"#6357A9",borderWidth:1,effect:"mono",clickColor:"#10A9BC"});
  await app.press("tab-Mix");
  await app.press("camera-rounded");
  await app.press("camera-border-plus");
  await app.type("camera-color","#FF1200");
  await app.press("camera-color-apply");
  await app.press("camera-avoid");
  await app.press("denoise-mic");
  await app.press("normalize-audio");
  expect(snapshot(app).project.style).toMatchObject({cameraShape:"rounded",cameraBorderWidth:1,cameraBorderColor:"#FF1200",
    cameraAvoidClicks:true,micNoiseReduction:true,normalizeAudio:true});
});

test("editor: slider writes one revision; scrubbing writes none", async () => {
  const app = await open(fixture,opts);
  await app.dragAndHold("role:adjustable[Padding]", {x:60});
  expect(snapshot(app).revision).toBe(0);
  await app.drop();
  expect(snapshot(app).revision).toBe(1);
  await app.drag("role:adjustable[Source playhead]", {x:25});
  expect(app.texts().includes("00:00.00 / 00:12.00")).toBe(false);
  await app.drag("role:adjustable[In point]", {x:40});
  expect(snapshot(app).revision).toBe(1);
});

test("editor: Sensitive follows source time, hides the screen on gaps, and can review a draft", async () => {
  const app = await open(fixture, opts);
  await app.press("tab-Mask");
  await app.press("mask-highlight");
  expect(app.shows("mask-blur")).toBe(false);
  await app.press("mask-sensitive");
  await app.press("mask-blur");
  expect(app.shows("blur-warning")).toBe(true);
  expect(app.texts()).toContain("Blur intensity");
  await app.type("timecode","1.5"); await app.press("jump");
  await app.press("save-mask");
  const plane = app.layout("mask-plane")!, before = app.layout("guide-0")!;
  expect(app.enabled("track-mask")).toBe(true);
  await app.press("track-mask");
  expect(app.texts()).toContain("Track: 0 at 1.5");
  expect(snapshot(app).revision).toBe(2);
  await app.type("timecode","3"); await app.press("jump");
  expect(app.layout("guide-0")!.x > before.x + plane.width * .13).toBe(true);
  await app.press("review-gap");
  expect(app.texts()).toContain("00:06.00 / 00:12.00");
  expect(app.shows("lost-screen")).toBe(true);
  expect(app.layout("guide-0")!.width).toBe(app.layout("mask-plane")!.width);
  await app.press("review-motion");
  expect(app.texts()).toContain("Rendered draft");
  expect(app.shows("lost-screen")).toBe(false);
  expect(app.shows("mask-plane")).toBe(false);
  await app.press("source");
  await app.press("mask-strength-plus");
  expect(app.enabled("review-motion")).toBe(false);
  expect(app.enabled("export-gif")).toBe(false);
  expect(app.shows("GIF · 15 fps · silent")).toBe(true);
  expect(app.accessibility("id:export-gif")?.name).toBe("Export GIF at 15 fps without audio");
  await app.press("discard-mask");
  expect(app.enabled("export-gif")).toBe(true);
  expect(app.shows("GIF · 15 fps · silent")).toBe(true);
  await app.press("mask-strength-plus");
  await app.press("save-mask");
  expect(snapshot(app).project.masks[0].tracking.keyframes.length).toBe(3);
  await app.clear("mask-field-0"); await app.type("mask-field-0","32");
  await app.press("save-mask");
  expect(snapshot(app).project.masks[0].tracking === undefined).toBe(true);
  expect(app.shows("review-gap")).toBe(false);
  await app.press("undo");
  expect(snapshot(app).project.masks[0].tracking.keyframes.length).toBe(3);
  expect(app.shows("review-gap")).toBe(true);
});

test("editor: highlights disappear on lost motion; clearing the path reseeds from a visible frame", async () => {
  const app = await open(fixture, {width:1130,height:910});
  await app.press("tab-Mask");
  await app.press("mask-highlight");
  await app.press("save-mask");
  await app.press("track-mask");
  await app.press("mask-review-gap");
  expect(app.shows("lost-screen")).toBe(false);
  expect(app.shows("guide-0")).toBe(false);
  await app.type("timecode","3"); await app.press("jump");
  expect(app.shows("guide-0")).toBe(true);
  await app.press("clear-tracking");
  const {project,revision}=snapshot(app);
  expect(revision).toBe(3);
  expect(project.masks[0]).toMatchObject({kind:"highlight",x:0.4});
  expect(project.masks[0].tracking === undefined).toBe(true);
  expect(app.shows("track-mask")).toBe(true);
  await app.press("undo");
  expect(snapshot(app).project.masks[0].tracking.keyframes.length).toBe(3);
  await app.press("undo");
  expect(snapshot(app).project.masks[0].tracking === undefined).toBe(true);
  await app.press("redo");
  expect(snapshot(app).project.masks[0].tracking.keyframes.length).toBe(3);
});

test("editor: motion requires a saved source box; failed tracking never creates a path", async () => {
  const app = await open(fixture, opts);
  await app.press("tab-Mask");
  expect(app.shows("track-mask")).toBe(false);
  await app.press("save-mask");
  await app.press("render-preview");
  expect(app.enabled("track-mask")).toBe(false);
  await app.press("source");
  await app.clear("mask-field-2"); await app.type("mask-field-2","1");
  expect(app.enabled("track-mask")).toBe(false);
  await app.press("save-mask");
  await app.press("track-mask");
  expect(app.shows("tracking-error")).toBe(true);
  expect(app.shows("review-motion")).toBe(false);
  expect(snapshot(app).project.masks[0].tracking === undefined).toBe(true);
  expect(snapshot(app).revision).toBe(2);
});

test("editor: indexed timeline seeks across cuts and refreshes after rate edit and undo", async () => {
  const app=await open("./playback-index-fixture.tsx",opts);
  await app.waitFor("editor");
  expect(app.texts()).toContain("Export  00:24.00");
  await app.press("render-preview");
  await app.type("timecode","0.75");
  await app.submit("timecode");
  expect(app.texts()).toContain("00:00.75 / 00:24.00");
  await app.press("source");
  expect(app.texts()).toContain("00:01.50 / 00:48.00");
  await app.press("speed-2");
  expect(app.texts()).toContain("Export  00:12.00");
  await app.press("render-preview");
  await app.type("timecode","0.75");
  await app.submit("timecode");
  await app.press("source");
  expect(app.texts()).toContain("00:03.00 / 00:48.00");
  await app.press("undo");
  expect(app.texts()).toContain("Export  00:24.00");
  await app.press("render-preview");
  await app.type("timecode","24");
  await app.submit("timecode");
  await app.press("source");
  expect(app.texts()).toContain("00:47.75 / 00:48.00");
});
