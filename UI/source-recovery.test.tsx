// Every request stays in NSH's fixture. There is no recorder.
import { expect, open, test } from "nsh/test";
import { bridgePort } from "./connection";
const endpoint="http://127.0.0.1:"+bridgePort+"/api/";
const gone="Màn hình đã chọn không còn kết nối.";
const missing="Không tìm thấy cửa sổ. Hãy chọn lại nguồn quay.";
const outside="The selected area extends outside this display.";

const cases=[
  ["Display",gone," Bấm Refresh sources rồi chọn lại màn hình."],
  ["Region",gone," Bấm Refresh sources rồi chọn lại màn hình."],
  ["Region",outside," Bấm Refresh sources rồi kiểm tra vùng."],
  ["Window",missing," Bấm Refresh sources để cập nhật nguồn."],
  ["Display",outside,""],
  ["Window",gone,""],
  ["Region",missing,""],
  ["Region",outside+" Extra.",""],
  ["Display","Không tìm thấy micrô đã chọn.",""],
  ["Display","Hãy cho phép dùng camera trong Cài đặt hệ thống → Quyền riêng tư & Bảo mật.",""],
  ["Display","Đã dừng trước khi bắt đầu ghi.",""],
  ["Display","Capture did not become ready. Check macOS recording permissions.",""]
];
for(const [mode,error,hint] of cases) test("capture recovery copy: "+mode+" / "+error,async()=>{
  let started=false, loads=0;
  const idle={phase:"idle",preview:{state:"idle"},export:{state:"idle"}};
  const display={id:8,name:"Demo",width:1920,height:1080};
  const app=await open("./main.tsx",{platform:"linux",width:1000,height:660,clock:{},network:{
    [endpoint+"status"]:()=>({body:started?{...idle,phase:"error",error}:idle}),
    [endpoint+"sources"]:()=>{
      const refreshed=++loads>1;
      const smaller=error===outside ? [{...display,width:320,height:240}] : [];
      return {body:{displays:refreshed ? smaller : [display],
        windows:refreshed ? [] : [{id:6,name:"Notes",width:800,height:500}],microphones:[],cameras:[]}};
    },
    ["POST "+endpoint+"start"]:()=>{started=true;return {body:{...idle,phase:"starting"}};}
  }});
  await app.waitFor("On this Mac");
  await app.press("load-sources"); await app.waitFor("source-picker");
  await app.press("Source-"+mode); await app.press("Countdown-Off");
  await app.press("start"); await app.waitFor("Starting recorder…"); await app.wait(800);
  await app.waitFor("source-picker");
  expect(app.shows(error+hint)).toBe(true);
  expect(app.shows("Details")).toBe(false);
  expect(app.enabled("start")).toBe(true);
  expect(loads).toBe(1);
  if(hint) {
    await app.press("Refresh sources"); await app.waitFor("On this Mac");
    expect(loads).toBe(2);
    expect(app.shows(error+hint)).toBe(false);
    expect(app.enabled("start")).toBe(false);
  }
  expect(app.requests().filter(r=>r.method==="POST").map(r=>r.url)).toEqual([endpoint+"start"]);
});
