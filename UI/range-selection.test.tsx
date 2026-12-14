import { expect, open, test } from "nsh/test";

test("range controls handle gaps, equal speed, mixed speed and undo in a 96-cut project",async()=>{
  const app=await open("./range-selection-fixture.tsx",{width:1130,height:685});
  const mark=async (time:string,id:string)=>{
    await app.type("timecode",time);
    await app.press("jump");
    await app.press(id);
  };
  const select=async(a:string,b:string)=>{
    await app.press("select-all");
    await mark(a,"mark-in");
    await mark(b,"mark-out");
  };
  const chosen=(rate:number)=>app.accessibility("id:speed-"+rate)?.selected;
  await select("25.26","25.49");
  expect(app.enabled("trim")).toBe(false);
  expect(app.enabled("speed-1")).toBe(false);
  await select("25.5","26.25");
  expect(app.enabled("trim")).toBe(true);
  expect(chosen(2)).toBe(true);
  expect(chosen(1)).toBe(false);
  await select("23.5","24.25");
  expect(app.enabled("cut")).toBe(true);
  expect(chosen(1)).toBe(false);
  expect(chosen(2)).toBe(false);
  await app.press("speed-1");
  expect(chosen(1)).toBe(true);
  await app.press("undo");
  expect(chosen(1)).toBe(false);
  expect(chosen(2)).toBe(false);
});

test("dragging the out handle updates the rate without committing a project edit",async()=>{
  const app=await open("./range-selection-fixture.tsx",{width:1130,height:685});
  await app.type("timecode","8.0");
  await app.press("jump"); await app.press("mark-in");
  await app.type("timecode","14.0");
  await app.press("jump"); await app.press("mark-out");
  const selected=(r:number)=>app.accessibility("id:speed-"+r)?.selected;
  expect(selected(1)).toBe(true);
  expect(app.enabled("undo")).toBe(false);
  await app.drag("label:Out point",{x:240});
  expect(app.enabled("trim")).toBe(true);
  expect(selected(1)).toBe(false);
  expect(selected(2)).toBe(false);
  expect(app.enabled("undo")).toBe(false);
  await app.drag("label:Out point",{x:-240});
  expect(selected(1)).toBe(true);
  expect(app.enabled("undo")).toBe(false);
});

test("split stays disabled on both cut edges and within a gap after forward and backward seeks",async()=>{
  const app=await open("./range-selection-fixture.tsx",{width:1130,height:685});
  const at=async(t:string)=>{
    await app.type("timecode",t);
    await app.press("jump");
    return app.enabled("split");
  };
  for (const [t,enabled] of [["25.12",true],["25.25",false],["25.33",false],
    ["25.5",false],["25.62",true],["25.5",false],["25.1",true],["25",false]] as const) {
    expect(await at(t)).toBe(enabled);
  }
  expect(app.enabled("undo")).toBe(false);
  expect(app.enabled("cut")).toBe(false);
  expect(await at("25.12")).toBe(true);
  await app.press("split");
  expect(app.enabled("undo")).toBe(true);
  expect(app.enabled("split")).toBe(false);
  await app.press("undo");
  expect(app.enabled("split")).toBe(true);
});
