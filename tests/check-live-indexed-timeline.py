"""Run the NSH editor and real authenticated preview/export on a 96-cut project."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import session

UI = """
import {expect,open,test} from "nsh/test";
test("render and seek a real 96-cut project through rate edit and undo",async()=>{
  const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
  const preview=async()=>{
    await app.press("render-preview");
    await app.waitFor("Refresh draft",{timeout:100000});
    await app.press("draft");
  };
  const jump=async(value:string)=>{
    await app.clear("timecode"); await app.type("timecode",value); await app.press("jump");
  };
  await app.waitFor("editor");
  expect(app.texts()).toContain("Export  00:19.20");
  await preview();
  await jump("0.60");
  expect(app.texts()).toContain("00:00.60 / 00:19.20");
  await app.press("render-preview");
  await app.waitFor("Edited preview ready.",{timeout:30000});
  expect(app.texts()).toContain("00:00.60 / 00:19.20");

  await app.press("source");
  expect(app.texts()).toContain("00:01.20 / 00:38.40");
  // A removed source point has no draft clock. Open the following kept
  // frame, not the start of the movie; the removed tail maps to its end.
  await jump("20.25");
  expect(app.texts()).toContain("00:20.25 / 00:38.40");
  await app.press("draft");
  expect(app.texts()).toContain("00:10.20 / 00:19.20");
  await app.press("source");
  expect(app.texts()).toContain("00:20.40 / 00:38.40");
  await jump("38.35");
  await app.press("draft");
  expect(app.texts()).toContain("00:19.20 / 00:19.20");
  await app.press("source");

  await app.press("speed-2");
  expect(app.texts()).toContain("Export  00:09.60");
  await preview();
  await jump("0.60");
  expect(app.texts()).toContain("00:00.60 / 00:09.60");
  await app.press("source");
  expect(app.texts()).toContain("00:02.40 / 00:38.40");
  await app.press("undo");
  expect(app.texts()).toContain("Export  00:19.20");
  await jump("38.2");
  expect(app.texts()).toContain("00:38.20 / 00:38.40");
  await app.press("redo");
  expect(app.texts()).toContain("Export  00:09.60");
  await app.press("export-mp4");
  await app.waitFor("render-progress",{timeout:12000});
});
"""


def inspect(movie, per_cut, fps=30):
    sizes = [per_cut]*96 if isinstance(per_cut,int) else per_cut
    expected_colors = [2-index%2 for index,n in enumerate(sizes) for _ in range(n)]
    probe = json.loads(sp.check_output(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","frame=best_effort_timestamp:stream=time_base",
        "-of","json",str(movie)],timeout=30))
    pts = [Fraction(frame["best_effort_timestamp"])*Fraction(probe["streams"][0]["time_base"])
           for frame in probe["frames"]]
    assert pts == [Fraction(i,fps) for i in range(len(expected_colors))], (movie,len(pts),pts[-8:])
    colors = sp.check_output(["ffmpeg","-v","error","-i",str(movie),"-vf","scale=2:2:flags=area,format=rgb24",
                             "-f","rawvideo","-threads","1","-"],timeout=60)
    assert len(colors) == len(pts)*12
    wrong, removed = [], []
    for frame,expected in enumerate(expected_colors):
        rgb = [sum(colors[frame*12+c:frame*12+12:3]) for c in range(3)]
        if not (rgb[expected]>400 and all(rgb[expected]>rgb[c]+250 for c in range(3) if c!=expected)):
            wrong.append(frame)
            if rgb[0] > max(rgb[1:])+250:
                removed.append(frame)
    # ffmpeg has decoded the complete picture; framemd5 hashes every full-sized frame.
    decoded = sp.check_output(["ffmpeg","-v","error","-i",str(movie),"-map","0:v:0",
                               "-f","framemd5","-"],timeout=60)
    return {"frames":len(pts),"wrong_color":wrong,"removed_red":removed,
            "decoded_sha256":hashlib.sha256(decoded).hexdigest()}



def seed(work, fps=30, fractional=False):
    # Each block contains equal counts of kept and discarded source frames.
    period = Fraction(1,2) if fps == 24 else Fraction(2,5)
    keep = int(period*fps/2)
    assert keep*2 == period*fps
    # In the fractional case keep the same output duration, but start and
    # end off the normalized 60 Hz grid, inside a wider region of valid color.
    begin = Fraction(57,1000) if fractional else 0
    colored = int(period*fps*3/4) if fractional else keep
    discarded = 2*keep-colored
    rgb = bytes((25,35,215))*128*72,bytes((25,192,35))*128*72,bytes((220,30,30))*128*72
    sp.run(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s","128x72","-r",str(fps),"-i","-",
            "-c:v","libx264","-threads","2","-pix_fmt","yuv420p",str(work/"screen.mov")],
           input=b"".join(rgb[i%2]*colored+rgb[2]*discarded for i in range(96)),check=True,timeout=30)
    project = {"screen":"screen.mov","duration":float(period*96),"sourceSize":{"width":128,"height":72},
               "style":{"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
                        "showCursor":False,"showClicks":False},
               "segments":[{"start":float(i*period+begin),"end":float((Fraction(i)+Fraction(1,2))*period+begin),"rate":1} for i in range(96)]}
    return project


def report(movies, diagnose):
    print(json.dumps(movies,sort_keys=True),flush=True)
    if not diagnose:
        assert not any(m["wrong_color"] for m in movies.values()), "Frame markers shifted across cuts."


def direct(root, work, diagnose, fps, mixed, fractional):
    project = seed(work,fps,fractional)
    keep = 12 if fps == 60 else 6
    data = work/"project.json"
    movies = {}
    cases = [("mixed",[1,1.5,2,.5]*24)] if mixed else [("preview",[1]*96),("export_2x",[2]*96)]
    for key,rates in cases:
        data.write_text(json.dumps({**project,"segments":[{**s,"rate":rate} for s,rate in zip(project["segments"],rates)]}))
        out = work/f"{key}.mp4"
        sp.run([sys.executable,str(root/"Render/render.py"),"--project",str(data),"--output",str(out),
                "--width","128","--height","72","--fps",str(fps)],check=True,timeout=90,stdout=sp.DEVNULL)
        movies[key] = inspect(out,[int(keep/rate) for rate in rates],fps)
    report(movies,diagnose)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT,help="Project checkout, including the baseline for comparison.")
    parser.add_argument("--diagnose",action="store_true",help="Report known visual mismatches instead of failing.")
    parser.add_argument("--direct",action="store_true",help="Test the same cut oracle directly at 128×72 without NSH.")
    parser.add_argument("--fps",type=int,choices=(24,30,60),default=30,help="Source and output frame rate in --direct mode.")
    parser.add_argument("--mixed",action="store_true",help="Only test alternating edit speeds in --direct mode.")
    parser.add_argument("--fractional",action="store_true",help="Offset every source cut by 57 ms in --direct mode.")
    args = parser.parse_args()
    if (args.fps!=30 or args.mixed or args.fractional) and not args.direct:
        parser.error("--mixed, --fractional or non-default --fps needs --direct")
    root = args.root.resolve()
    with TemporaryDirectory(prefix="stillframe-indexed-live-") as folder:
        temp = Path(folder)
        if args.direct:
            direct(root,temp,args.diagnose,args.fps,args.mixed,args.fractional)
            return
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            port = listener.getsockname()[1]
        token = secrets.token_hex(32)
        session.PORT = port
        ui = session.stage_ui(root,temp/"app",token)
        test = ui/"indexed-live.test.tsx"
        test.write_text(UI,encoding="utf-8")
        manifest = ui/"nsh.json"
        config = json.loads(manifest.read_text())
        for rule in config["capabilities"]["network"]["http"]:
            rule["port"] = port
        manifest.write_text(json.dumps(config))
        project_id = str(uuid4())
        work = temp/"projects"/project_id
        work.mkdir(parents=True)
        project = seed(work)
        data = work/"project.json"
        data.write_text(json.dumps(project))
        env = {**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
               "STILLFRAME_DATA":str(work.parent),"STILLFRAME_PYTHON":sys.executable,
               "STILLFRAME_CAPTURE":str(temp/"no-native-capture")}
        def api(route,body=None):
            request = Request(f"http://127.0.0.1:{port}/api/{route}",
                data=None if body is None else json.dumps(body).encode(),
                headers={"X-Stillframe":token,"Content-Type":"application/json"})
            with urlopen(request,timeout=5) as response:
                return json.load(response)
        bridge = sp.Popen(["node",str(root/"bridge.mjs")],cwd=root,env=env)
        try:
            until = monotonic()+10
            while True:
                try:
                    api("status")
                    break
                except URLError:
                    if bridge.poll() is not None or monotonic()>until:
                        raise
                    sleep(.1)
            api("open",{"id":project_id})
            result = sp.run(["nsh","test","--release",test.name],cwd=ui,timeout=345)
            status = api("status")
            if result.returncode:
                print({x:status[x].get("message") or status[x]["state"] for x in ("preview","export")},file=sys.stderr)
                result.check_returncode()
            def wait_job(name):
                until = monotonic()+90
                while True:
                    job = api("status")[name]
                    if job["state"] == "done":
                        return job
                    assert job["state"] not in ("error","cancelled") and monotonic()<until, (name,job)
                    sleep(.25)
            wait_job("export")
            saved = json.loads(data.read_text())
            assert all(s["rate"] == 2 for s in saved["segments"])
            exported, = work.glob("Stillframe-*.mp4")
            api("project",{"projectId":project_id,"project":{**saved,"segments":project["segments"]}})
            api("preview",{})
            job = wait_job("preview")
            preview = work/f'preview-{job["rev"]}.mp4'
            download = temp/"fetched-preview.mp4"
            location = job["url"]
            if location.startswith("/"):
                location = f"http://127.0.0.1:{port}"+location
            with urlopen(location,timeout=20) as response:
                download.write_bytes(response.read())
            assert download.read_bytes() == preview.read_bytes()
            report({"preview":inspect(download,6),"export_2x":inspect(exported,3)},args.diagnose)
        finally:
            session.stop(bridge,10)


if __name__ == "__main__":
    main()
