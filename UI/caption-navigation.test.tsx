import { expect, open, test, type App } from "nsh/test";
const input="caption-input", pending="  Pending cue  ";
async function editor() {
  const app=await open("./caption-navigation-dialog-fixture.tsx",{platform:"linux",width:1000,height:720,clock:{}});
  await app.press("tab-Text"); await app.press("next-caption");
  await app.clear(input); await app.type(input,pending);
  expect(app.value(input)).toBe(pending);
  expect(app.shows("1 / 2")).toBe(true);
  return app;
}
const asked=(app:App,n:number)=>expect(app.shows("Asked "+n+"; updates 0; saved Alpha / Beta")).toBe(true);
const retained=(app:App,text=pending)=>{
  expect(app.value(input)).toBe(text);
  expect(app.shows("1 / 2")).toBe(true);
};
const trigger=async(app:App)=>{await app.press("next-caption");};
test("Delayed cue navigation stays on its original modal and consent target",async()=>{
  const app=await editor();
  await trigger(app); await trigger(app); await app.press("new-caption");
  asked(app,1); retained(app); expect(app.shows("Owner acquired")).toBe(true);
  expect(app.shows("Source range: 00:01.00 – 00:03.00")).toBe(true);
  expect(app.shows("00:01.00 / 00:08.00")).toBe(true);
  await app.press("unknown"); asked(app,1); retained(app); expect(app.shows("Owner clear")).toBe(true);
  await trigger(app); asked(app,2); expect(app.shows("Owner acquired")).toBe(true); await app.press("accept"); asked(app,2); expect(app.shows("Owner clear")).toBe(true);
  expect(app.value(input)).toBe("Beta");
  expect(app.shows("2 / 2")).toBe(true);
  expect(app.shows("Source range: 00:05.00 – 00:06.50")).toBe(true);
  expect(app.shows("00:05.00 / 00:08.00")).toBe(true);
});
for(const change of ["job","text","range","tab","target","srt","profile","mode"] as const) {
  test("Late cue discard cannot apply after "+change+" changed",async()=>{
    const app=await editor(); await trigger(app); asked(app,1);
    if(change==="job"){await app.press("toggle-job"); await app.press("toggle-job");}
    if(change==="mode"){await app.press("draft"); expect(app.shows("Rendered draft")).toBe(true); await app.press("source");}
    if(change==="profile"){await app.press("toggle-profile"); await app.press("toggle-profile");}
    if(change==="text") await app.type(input,"!");
    if(change==="range") await app.press("select-all");
    if(change==="tab"){await app.press("tab-Frame"); await app.press("tab-Text");}
    if(change==="target"){await app.press("replace-target"); await app.press("restore-target");}
    if(change==="srt"){await app.press("paste-srt"); await app.type("srt-input","unimported text");}
    const text=app.value(input)!; expect(typeof text).toBe("string");
    await app.press("accept"); asked(app,1); retained(app,text); expect(app.shows("Owner clear")).toBe(true);
    if(change==="srt") expect(app.value("srt-input")).toBe("unimported text");
    // A subsequent genuine request is fresh; the stale result is not reused.
    await trigger(app); asked(app,2); expect(app.shows("Owner acquired")).toBe(true); await app.press("accept"); asked(app,2); expect(app.shows("Owner clear")).toBe(true);
    expect(app.value(input)).toBe("Beta");
    if(change==="srt") expect(app.value("srt-input")).toBe("unimported text");
  });
}
test("An unmounted editor releases only its own token; a late answer cannot consume the next editor",async()=>{
  const app=await editor(); await trigger(app); asked(app,1);
  expect(app.shows("Owner acquired")).toBe(true);
  await app.press("leave"); expect(app.shows("editor")).toBe(false);
  expect(app.shows("Owner clear")).toBe(true);
  await app.press("return"); await app.press("tab-Text"); await app.press("next-caption");
  await app.clear(input); await app.type(input,pending); await trigger(app); asked(app,2);
  expect(app.shows("Owner acquired")).toBe(true); retained(app);
  await app.press("accept-old"); asked(app,2);
  expect(app.shows("Owner acquired")).toBe(true); retained(app);
  await app.press("accept"); asked(app,2); expect(app.shows("Owner clear")).toBe(true);
  expect(app.value(input)).toBe("Beta"); expect(app.shows("2 / 2")).toBe(true);
});
