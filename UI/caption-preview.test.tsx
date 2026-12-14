import { expect, open, test } from "nsh/test";

test("overlapping source cues keep first-cue priority across boundaries and seek direction", async () => {
  const app=await open("./caption-preview-fixture.tsx",{width:1130,height:685});
  const jump=async(t:string)=>{await app.type("timecode",t); await app.press("jump");};
  await jump("0.25");
  expect(app.shows("First cue")).toBe(true);
  expect(app.shows("Second cue")).toBe(false);
  await jump("0.50");
  expect(app.shows("First cue")).toBe(false);
  expect(app.shows("Second cue")).toBe(true);
  await jump("0.90");
  expect(app.shows("Second cue")).toBe(false);
  await jump("3.55");
  expect(app.shows("Cue 19")).toBe(true);
  await jump("0.21");
  expect(app.shows("First cue")).toBe(true);
  await app.press("render-preview");
  expect(app.shows("Rendered draft")).toBe(true);
  expect(app.shows("First cue")).toBe(false);
  await app.press("source");
  expect(app.shows("First cue")).toBe(true);
});
