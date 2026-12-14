"""Check a narrow synthetic screen through actual live NSH draft and exports."""
import os
import json
from pathlib import Path
import secrets
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import Request, urlopen
from urllib.error import URLError
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import session

UI=r"""
import {expect,open,test} from "nsh/test";
test("render a thin source through draft, MP4 and GIF",async()=>{
 const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
 await app.waitFor("editor");
 await app.press("render-preview");
 await app.waitFor("Edited preview ready.",{timeout:15000});
 expect(app.enabled("draft")).toBe(true);
 await app.press("export-mp4"); await app.waitFor("Copy path",{timeout:25000});
 await app.press("export-gif"); await app.waitFor("Copy path",{timeout:25000});
});
"""

def command(*args):
    return sp.check_output(args,timeout=30)

def check_file(path, size, content_size, count, fps, masked=False):
    info=json.loads(command("ffprobe","-v","error","-select_streams","v:0","-show_frames","-show_streams",
        "-show_entries","frame=best_effort_timestamp_time:stream=width,height","-of","json",path))
    [stream]=info["streams"]
    width,height=size
    assert (stream["width"],stream["height"])==size,stream
    pts=[float(row["best_effort_timestamp_time"]) for row in info["frames"]]
    assert len(pts)==count and all(abs(t-i/fps)<.005 for i,t in enumerate(pts)),pts
    limit=[] if masked else ["-frames:v","1"]
    pix=command("ffmpeg","-v","error","-i",path,*limit,"-fps_mode","passthrough","-pix_fmt","rgb24","-threads","1","-f","rawvideo","-")
    def red(x,y):
        n=3*(y*width+x)
        r,g,b=pix[n:n+3]
        return r>170 and g<45 and b<45
    cw,ch=content_size
    x,y=(width-cw)//2,(height-ch)//2
    assert red(x+cw//2,y+ch//2) == (not masked)
    if not masked:
        assert red(x+cw//3,y+ch//3)
        # Allow at most two pixels around chroma boundaries, but detect a
        # region stretched to fill the canvas rather than fitted to it.
        rxs=[u for u in range(width) if red(u,height//2)]
        rys=[v for v in range(height) if red(width//2,v)]
        assert abs(len(rxs)-cw)<=2 and abs(len(rys)-ch)<=2, (len(rxs),len(rys),cw,ch)
        assert abs(rxs[0]-x)<=2 and abs(rys[0]-y)<=2, (rxs[0],rys[0],x,y)
    if width>cw:
        assert not red(0,height//2)
    if height>ch:
        assert not red(width//2,0)
    if masked:
        assert len(pix)==width*height*3*count and max(pix)<30, (path,len(pix),max(pix))
    print(path.suffix,size, "content",content_size, "frames",count,"masked",masked,flush=True)

def seed(project,width,height,masked=False):
    project.mkdir(exist_ok=True)
    command("ffmpeg","-v","error","-y","-f","lavfi","-i",f"color=red:s={width}x{height}:r=30:d=1",
            "-c:v","libx264","-threads","2",project/"screen.mov")
    spec={"screen":"screen.mov","duration":1,
          "sourceSize":{"width":width,"height":height},
          "segments":[{"start":0,"end":1,"rate":1}],
          "style":{"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
                   "background":"#000000","showCursor":False,"showClicks":False}}
    if masked:
        spec["masks"]=[{"kind":"solid","color":"#000000","start":0,"end":1,"x":0,"y":0,"width":1,"height":1}]
    (project/"project.json").write_text(json.dumps(spec))

def live(tmp):
    id=str(uuid4())
    project=tmp/"data"/id
    project.parent.mkdir()
    seed(project,2048,64)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token=secrets.token_hex(32)
    env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
         "STILLFRAME_DATA":str(project.parent),"STILLFRAME_PYTHON":sys.executable}
    bridge=sp.Popen(["node",ROOT/"bridge.mjs"],cwd=ROOT,env=env)
    def api(route,body=None):
        req=Request(base+"/api/"+route,data=None if body is None else json.dumps(body).encode(),
                    headers={"X-Stillframe":token,"Content-Type":"application/json"})
        with urlopen(req,timeout=3) as response:
            return json.load(response)
    try:
        start=monotonic()
        while True:
            try:
                api("status")
                break
            except URLError:
                if monotonic()>start+6: raise
                sleep(.05)
        api("open",{"id":id})
        session.PORT=port
        ui=session.stage_ui(ROOT,tmp/"app",token)
        manifest=ui/"nsh.json"
        cfg=json.loads(manifest.read_text())
        for rule in cfg["capabilities"]["network"]["http"]:
            rule["port"]=port
        manifest.write_text(json.dumps(cfg))
        (ui/"thin.test.tsx").write_text(UI)
        sp.run(["nsh","test","--release","thin.test.tsx"],cwd=ui,timeout=65,check=True)
        [preview]=project.glob("preview-*.mp4")
        [mp4]=project.glob("Stillframe-*.mp4")
        [gif]=project.glob("Stillframe-*.gif")
        check_file(preview,(960,64),(960,30),30,30)
        check_file(mp4,(1920,64),(1920,60),30,30)
        check_file(gif,(960,64),(960,30),15,15)
    finally:
        session.stop(bridge,10)

def main():
    with TemporaryDirectory(prefix="stillframe-thin-source-") as tmp:
        tmp=Path(tmp)
        live(tmp)
        project=tmp/"portrait"
        seed(project,64,2048,masked=True)
        for suffix,fps in (("mp4",30),("gif",15)):
            out=tmp/("masked."+suffix)
            command(sys.executable,"-B",ROOT/"Render/render.py","--project",project/"project.json",
                    "--output",out,"--fps",str(fps))
            check_file(out,((64,1920) if suffix=="mp4" else (64,960)),
                       ((60,1920) if suffix=="mp4" else (30,960)),fps,fps,masked=True)
    print("THIN SOURCE QA COMPLETE")

if __name__=="__main__":
    main()
