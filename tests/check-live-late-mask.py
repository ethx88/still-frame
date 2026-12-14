"""Track a real delayed 1080p source through the editor and verify the exported pixels."""
import argparse
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import monotonic,sleep
from urllib.error import URLError
from urllib.request import Request,urlopen
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import session

module=importlib.util.spec_from_file_location("mask_hd",ROOT/"tests/check-vfr-mask-hd.py")
hd=importlib.util.module_from_spec(module)
module.loader.exec_module(hd)
F=Fraction
SOURCE=F("0.350")
DURATION=SOURCE+F("1.8")
CUTS=[(SOURCE+F(a),SOURCE+F(b),F(r)) for a,b,r in (
    (".113","1.279","1.25"),("1.303","1.453",".75"),("1.482","1.706","2"),("1.717","1.8","1")
)]

UI="""
import {expect,open,test} from "nsh/test";
test("track mask saved through the real local bridge",async()=>{
  const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
  await app.waitFor("editor");
  await app.press("tab-Mask");
  await app.press("next-mask");
  await app.clear("timecode"); await app.type("timecode","0.450"); await app.press("jump");
  expect(app.enabled("track-mask")).toBe(true);
  await app.press("track-mask");
  if (oldTracker) {
    await app.waitFor("tracking-error",{timeout:60000});
    expect(app.shows("review-motion")).toBe(false);
  } else {
    await app.waitFor("review-motion",{timeout:60000});
    expect(app.shows("mask-gaps")).toBe(true);
    await app.press("export-mp4");
    await app.waitFor("Copy path",{timeout:60000});
  }
});
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracker",required=True,type=Path)
    parser.add_argument("--expect-rejection",action="store_true")
    parser.add_argument("--format-end-includes-gap",action="store_true")
    args=parser.parse_args()
    if args.expect_rejection and args.format_end_includes_gap:
        parser.error("The old rejection requires a container duration that excludes the video gap.")
    with TemporaryDirectory(prefix="stillframe-live-late-mask-") as folder:
        temp=Path(folder)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            port=listener.getsockname()[1]
        token=secrets.token_hex(32)
        session.PORT=port
        ui=session.stage_ui(ROOT,temp/"app",token)
        test=ui/"late-mask.test.tsx"
        test.write_text("const oldTracker = "+str(args.expect_rejection).lower()+";\n"+UI)
        manifest=ui/"nsh.json"
        config=json.loads(manifest.read_text())
        for rule in config["capabilities"]["network"]["http"]:
            rule["port"]=port
        manifest.write_text(json.dumps(config))
        id=str(uuid4())
        work=temp/"projects"/id
        work.mkdir(parents=True)
        screen=work/"screen.mov"
        if args.format_end_includes_gap:
            raw=temp/"delayed.mov"
            hd.encode(raw,SOURCE)
            # Earlier system sound makes the file span include the video gap.
            sp.run(["ffmpeg","-v","error","-copyts","-i",str(raw),"-f","lavfi","-i",
                    "anullsrc=r=48000:cl=stereo:d=2.15","-map","0:v:0","-map","1:a:0",
                    "-c:v","copy","-c:a","pcm_s16le",str(screen)],check=True,timeout=60)
        else:
            hd.encode(screen,SOURCE)
        info=json.loads(sp.check_output(["ffprobe","-v","error","-show_entries",
                     "stream=start_time,duration:format=duration","-of","json",str(screen)]))
        assert F(info["streams"][0]["duration"])==F("1.8")
        assert F(info["format"]["duration"])==(DURATION if args.format_end_includes_gap else F("1.8")),info
        clock=hd.vfr.timestamps(screen)
        assert len(clock)==99 and clock[0]==SOURCE,(len(clock),clock[0])
        _,(x,y)=hd.motion.scene(6)
        seed={"kind":"solid","color":"#263655","start":float(SOURCE),"end":float(DURATION),
              "x":(4*x+2)/hd.W,"y":(4*y+1)/hd.H,
              "width":hd.motion.PW/hd.motion.W,"height":hd.motion.PH/hd.motion.H}
        if args.format_end_includes_gap:
            invalid=temp/"invalid.json"
            invalid.write_text(json.dumps({**seed,"anchor":.45,"end":float(DURATION)+.15}))
            invalid_out=temp/"invalid-track.json"
            result=sp.run([str(args.tracker.resolve()),"--source",str(screen),"--mask",str(invalid),
                           "--output",str(invalid_out)],capture_output=True,text=True,timeout=30)
            assert result.returncode and "extends beyond the source" in result.stderr and not invalid_out.exists()
        cuts=[tuple(map(float,row)) for row in CUTS]
        project={"screen":"screen.mov","duration":float(DURATION),
                 "sourceSize":{"width":hd.W,"height":hd.H},
                 "style":{"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
                          "showCursor":False,"showClicks":False},
                 "segments":[{"start":a,"end":b,"rate":r} for a,b,r in cuts],"masks":[seed]}
        data=work/"project.json"
        data.write_text(json.dumps(project))
        env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
             "STILLFRAME_DATA":str(work.parent),"STILLFRAME_PYTHON":sys.executable,
             "STILLFRAME_SWIFT_TRACKER":str(args.tracker.resolve()),"STILLFRAME_CAPTURE":str(temp/"no-native-capture")}
        def api(route,body=None):
            req=Request(f"http://127.0.0.1:{port}/api/{route}",
                        data=None if body is None else json.dumps(body).encode(),
                        headers={"X-Stillframe":token,"Content-Type":"application/json"})
            with urlopen(req,timeout=5) as res:
                return json.load(res)
        bridge=sp.Popen(["node",str(ROOT/"bridge.mjs")],cwd=ROOT,env=env)
        try:
            until=monotonic()+10
            while True:
                try:
                    api("status")
                    break
                except URLError:
                    if bridge.poll() is not None or monotonic()>until:
                        raise
                    sleep(.1)
            api("open",{"id":id})
            sp.run(["nsh","test","--release",test.name],cwd=ui,check=True,timeout=150)
            status=api("status")["tracking"]
            saved=json.loads(data.read_text())
            track=saved["masks"][0].get("tracking")
            exports=list(work.glob("Stillframe-*.mp4"))
            if args.expect_rejection:
                assert status["state"]=="error" and "extends beyond the source" in status["message"],status
                assert track is None and not exports
                print("PASS: old Track Motion reproduces the rejection and saves no path.")
                return
            assert status["state"]=="done" and status["backend"]=="swift",status
            assert track and track["keyframes"] and track["lost"],track
            out,=exports
            n=round(sum((b-a)/r for a,b,r in CUTS)*30)
            assert hd.vfr.timestamps(out)==[F(i,30) for i in range(n)]
            red,black=hd.inspect(out,n)
            required=hd.vfr.required_blackout(cuts,track,30,n)
            control=hd.render(work,{**saved,"masks":[]},"positive-control",30)
            marked,control_black=hd.inspect(control,n)
            assert not red and required<=black and not control_black
            assert len(marked)>n//2 and 0<len(black)<n-5
            print(json.dumps({"frames":n,"black":sorted(black),"controlRed":len(marked),"leaks":len(red)}))
        finally:
            session.stop(bridge,10)

if __name__=="__main__":
    main()
