// Staged by tests/check-live-ui.py. The only live networking permitted by
// the manifest is the private test bridge. No native sources are queried.
import { expect,open,test } from "nsh/test";
test("demo through real local bridge and MP4 exporter",async()=>{
  const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
  await app.waitFor("On this Mac");
  await app.press("demo");
  await app.waitFor("editor");
  await app.press("speed-2");
  await app.press("frame-border-plus");
  await app.press("tab-Mask");
  await app.press("save-mask");
  if (testTracking) {
    await app.press("track-mask");
    await app.waitFor("review-motion",{timeout:30000});
  }
  await app.press("render-preview");
  await app.waitFor("Edited preview ready.",{timeout:30000});
  await app.press("export-mp4");
  await app.waitFor("Copy path",{timeout:30000});
  expect(app.shows("save")).toBe(true);
});
