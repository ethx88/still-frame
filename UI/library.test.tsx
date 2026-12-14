// Drive the application's Projects page. The bridge's order is intentional.
import {expect,open,test} from "nsh/test";
import {bridgePort} from "./connection";

const api="http://127.0.0.1:"+bridgePort+"/api/";
const rows=Array.from({length:200},(_,i)=>({
  id:i.toString(16).padStart(8,"0")+"-dbfe-4251-b7be-1234edcaface",
  title:i===199?"Đồ án cuối kỳ":i===198?undefined:"Fieldnotes "+i,
  duration:5,updatedAt:"2026-12-14T12:00:00Z"
}));
async function library(list:()=>typeof rows,delay=0) {
  const idle={phase:"idle",export:{state:"idle"},preview:{state:"idle"}};
  const app=await open("./main.tsx",{platform:"macos",width:1000,height:660,clock:{},network:{
    [api+"status"]:{body:idle},[api+"projects"]:()=>({delay,body:{projects:list()}}),
    ["POST "+api+"open"]:req=>{
      const item=rows.find(row=>row.id===JSON.parse(req.body!).id)!;
      return {body:{...idle,phase:"editing",projectId:item.id,project:{title:item.title,
        duration:5,segments:[{start:0,end:5,rate:1}],screen:"screen.mov",style:{},zooms:[],captions:[]}}};
    }
  }});
  await app.waitFor("On this Mac");
  await app.press("projects"); await app.waitFor("project-search");
  return app;
}

test("Projects shows a bounded page in bridge order and Refresh keeps the query, not the old rows",async()=>{
  let data=rows;
  const app=await library(()=>data);
  const titles=()=>app.texts().filter(t=>t.startsWith("Fieldnotes "));
  expect(titles()).toEqual(data.slice(0,24).map(r=>r.title));
  expect(app.shows("Showing 24 of 200")).toBe(true);
  for(const id of ["project-search","clear-search","Refresh","open-"+rows[0].id])
    expect(app.layout(id)?.clipped).toBe(false);
  await app.type("project-search","fieldnotes");
  expect(app.shows("Showing 24 of 198")).toBe(true);
  await app.scroll("project-list",3000);
  expect(app.layout("more-projects")?.clipped).toBe(false);
  await app.press("more-projects");
  expect(titles()).toEqual(data.slice(0,48).map(r=>r.title));
  expect(app.requests().length).toBe(2);
  data=[{...rows[0],title:"Fieldnotes updated"},...rows.slice(1)];
  await app.press("Refresh"); await app.waitFor("Fieldnotes updated");
  expect(app.value("project-search")).toBe("fieldnotes");
  expect(titles()).toEqual(data.slice(0,24).map(r=>r.title));
  expect(app.layout("open-"+rows[0].id)?.clipped).toBe(false);
  expect(app.requests().filter(r=>r.url===api+"projects").length).toBe(2);
});

test("Title or visible short ID searches all projects locally; only Open enters the editor",async()=>{
  const app=await library(()=>rows);
  const last=rows[199];
  expect(app.shows("open-"+last.id)).toBe(false);
  await app.type("project-search","edcaface"); // Hidden UUID suffix is not searchable.
  expect(app.shows("No matching projects. Try a different title or short ID.")).toBe(true);
  expect(app.count("Open")).toBe(0);
  await app.keyboard.press("mod+a"); await app.keyboard.press("backspace");
  expect(app.value("project-search")).toBe("");
  expect(app.count("Open")).toBe(24);
  await app.type("project-search","Recording 000000c6");
  expect(app.shows("open-"+rows[198].id)).toBe(true);
  expect(app.accessibility("id:open-"+rows[198].id)?.name).toBe("Open Recording 000000c6");
  await app.press("clear-search"); await app.type("project-search","000000C7");
  expect(app.shows("1 match")).toBe(true);
  expect(app.shows("open-"+last.id)).toBe(true);
  await app.clear("project-search"); await app.type("project-search","  ĐỒ ÁN  ");
  expect(app.shows("open-"+last.id)).toBe(true);
  await app.clear("project-search"); await app.type("project-search","do an cuoi ky");
  await app.keyboard.press("enter");
  expect(app.layout("open-"+last.id)?.clipped).toBe(false);
  expect(app.shows("more-projects")).toBe(false);
  expect(app.requests().length).toBe(2);
  await app.press("open-"+last.id); await app.waitFor("editor");
  expect(app.value("project-title")).toBe(last.title);
  expect(app.requests().filter(r=>r.method==="POST").map(r=>[r.url,JSON.parse(r.body!)])).toEqual([[api+"open",{id:last.id}]]);
  await app.press("projects"); await app.waitFor("project-search");
  expect(app.value("project-search")).toBe("");
  expect(app.shows("Showing 24 of 200")).toBe(true);
});

test("Empty library and a final partial page are distinct from an empty search",async()=>{
  let data=rows.slice(0,0);
  const app=await library(()=>data);
  expect(app.shows("No projects yet. Start a recording or open the demo.")).toBe(true);
  expect(app.shows("more-projects")).toBe(false);
  data=rows.slice(0,25);
  await app.press("Refresh"); await app.waitFor("Showing 24 of 25");
  await app.scroll("project-list",3000); await app.press("more-projects");
  expect(app.count("Open")).toBe(25);
  expect(app.shows("more-projects")).toBe(false);
  await app.type("project-search","fieldnotes");
  expect(app.layout("open-"+rows[0].id)?.clipped).toBe(false);
  expect(app.count("Open")).toBe(24);
});

test("Open buttons identify duplicate projects by visible short ID across paging, search and refresh",async()=>{
  const target=rows[199];
  let data=[{...rows[0],title:target.title},{...rows[1],title:""},{...rows[2],title:"   "},...rows.slice(3,24),target];
  const app=await library(()=>data);
  const name=(i:number)=>app.accessibility("id:open-"+data[i].id)?.name;
  expect(name(0)).toBe("Open Đồ án cuối kỳ · 00000000");
  expect(name(1)).toBe("Open Recording 00000001");
  expect(name(2)).toBe("Open Recording 00000002");
  await app.scroll("project-list",3000); await app.press("more-projects");
  expect(name(24)).toBe("Open Đồ án cuối kỳ · 000000c7");
  await app.type("project-search","do an");
  expect(app.count("Open")).toBe(2);
  expect(name(0)).toBe("Open Đồ án cuối kỳ · 00000000");
  expect(name(24)).toBe("Open Đồ án cuối kỳ · 000000c7");
  data=[{...data[0],title:"Đồ án mới"},...data.slice(1)];
  await app.press("Refresh"); await app.waitFor("Đồ án mới");
  expect(name(0)).toBe("Open Đồ án mới · 00000000");
  expect(name(24)).toBe("Open Đồ án cuối kỳ · 000000c7");
  expect(app.requests().length).toBe(3);
  await app.press("role:button[Open Đồ án cuối kỳ · 000000c7]"); await app.waitFor("editor");
  expect(app.value("project-title")).toBe(target.title);
  expect(app.requests().filter(r=>r.method==="POST").map(r=>[r.url,JSON.parse(r.body!)])).toEqual([[api+"open",{id:target.id}]]);
});

// Three non-matches mean the first new result isn't row 25 of the unfiltered data.
const mixed=rows.slice(0,55).map((r,i)=>({...r,title:[0,8,30].includes(i)?"Other":"Đồ án cuối kỳ"}));
const filtered=mixed.filter(r=>r.title!=="Other");
async function toMore(app:Awaited<ReturnType<typeof library>>) {
  await app.type("project-search","do an");
  expect(app.shows("Showing 24 of 52")).toBe(true);
  // Search -> Clear -> Refresh -> 24 Open buttons -> Show more.
  for(let i=0;i<27;i++) await app.keyboard.press("tab");
  expect(app.layout("more-projects")?.clipped).toBe(false);
}

for(const end of [48,52]) test("Keyboard Show more reveals and opens the first new result of "+end,async()=>{
  const app=await library(()=>mixed);
  await toMore(app);
  await app.keyboard.press("enter");
  expect(app.shows("Showing 48 of 52")).toBe(true);
  expect(app.layout("open-"+filtered[24].id)?.clipped).toBe(false);
  if(end===52) {
    // Tab through the new batch to Show more. This time it disappears.
    for(let i=0;i<24;i++) await app.keyboard.press("tab");
    await app.keyboard.press("space");
    expect(app.shows("52 matches")).toBe(true);
    expect(app.shows("more-projects")).toBe(false);
  }
  const target=filtered[end===48?24:48];
  expect(app.layout("open-"+target.id)?.clipped).toBe(false);
  expect(app.accessibility("id:open-"+target.id)?.name).toBe("Open Đồ án cuối kỳ · "+target.id.slice(0,8));
  expect(app.requests().length).toBe(2);
  await app.keyboard.press("enter");
  await app.waitFor("editor");
  expect(app.requests().filter(r=>r.method==="POST").map(r=>[r.url,JSON.parse(r.body!)])).toEqual([[api+"open",{id:target.id}]]);
});

test("Pointer Show more leaves the scroll position alone; 24 projects need no button",async()=>{
  let data=rows.slice(0,24);
  const app=await library(()=>data);
  expect(app.shows("more-projects")).toBe(false);
  data=rows.slice(0,52);
  await app.press("Refresh"); await app.waitFor("Showing 24 of 52");
  await app.scroll("project-list",3000);
  const last="open-"+data[23].id;
  const y=app.layout(last)!.y;
  await app.press("more-projects");
  expect(app.shows("Showing 48 of 52")).toBe(true);
  expect(app.layout(last)?.y).toBe(y);
  expect(app.requests().length).toBe(3);
});

test("New search during a refresh cancels the previous page's focus target",async()=>{
  let data=mixed;
  const app=await library(()=>data,800);
  await toMore(app);
  data=[filtered[24],...mixed.filter(item=>item!==filtered[24])];
  await app.keyboard.press("mod+o");
  await app.keyboard.press("enter");
  expect(app.shows("Showing 48 of 52")).toBe(true);
  expect(app.enabled("open-"+filtered[24].id)).toBe(false);
  await app.clear("project-search"); await app.type("project-search","do an cuoi ky");
  await app.wait(900);
  expect(app.shows("Showing 24 of 52")).toBe(true);
  expect(app.layout("open-"+filtered[24].id)?.clipped).toBe(false);
  await app.keyboard.press("mod+a"); await app.keyboard.press("backspace");
  expect(app.value("project-search")).toBe("");
  expect(app.requests().map(r=>r.method+" "+r.url)).toEqual(["GET "+api+"status","GET "+api+"projects","GET "+api+"projects"]);
});
