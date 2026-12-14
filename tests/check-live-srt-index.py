"""Compare an actual live NSH standalone subtitle export byte-for-byte against a baseline."""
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
test("export standalone SRT after reopening a dense project",async()=>{
 const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
 await app.waitFor("editor",{timeout:20000});
 await app.press("tab-Text");
 expect(app.enabled("export-srt")).toBe(true);
 await app.press("export-srt");
 await app.waitFor("Copy path",{timeout:15000});
});
"""

def seed(project):
    project.mkdir(exist_ok=True)
    sp.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=blue:s=160x90:r=30:d=12",
            "-c:v","libx264","-threads","2",project/"screen.mov"],check=True,timeout=30)
    spec={"screen":"screen.mov","duration":12,
          "sourceSize":{"width":160,"height":90},
          "segments":[{"start":i*.02,"end":i*.02+.011,"rate":[.5,1,1.5,2][i%4]} for i in range(512)],
          "captions":[{"start":(m%2000)/200,"end":min(12,(m%2000)/200+.043+(m%7)*.003),"text":f"Câu Việt {m}"} for m in range(3000)],
          "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}
    (project/"project.json").write_text(json.dumps(spec))
    return spec

def live(tmp, baseline):
    id=str(uuid4())
    project=tmp/"data"/id
    project.parent.mkdir()
    spec=seed(project)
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
        (ui/"srt.test.tsx").write_text(UI)
        sp.run(["nsh","test","--release","srt.test.tsx"],cwd=ui,timeout=65,check=True)
        [srt]=project.glob("Captions-*.srt")
        expected=sp.check_output(["node","--input-type=module","-e",
            "import {readFileSync} from 'node:fs';import {pathToFileURL} from 'node:url';"
            "const old=await import(pathToFileURL(process.argv[1]));"
            "process.stdout.write(old.formatEditedSrt(JSON.parse(readFileSync(process.argv[2],'utf8'))));",
            baseline/"subtitles.mjs",project/"project.json"],timeout=30)
        assert expected and srt.read_bytes()==expected
        assert json.loads((project/"project.json").read_text())==spec
        assert not list(project.glob("*.mp4"))
        assert srt.stat().st_mode & 0o777==0o600
        print("LIVE SRT QA COMPLETE",len(expected),"identical bytes")
    finally:
        session.stop(bridge,10)

if __name__=="__main__":
    with TemporaryDirectory(prefix="stillframe-live-srt-") as tmp:
        live(Path(tmp),Path(sys.argv[1]).resolve())
