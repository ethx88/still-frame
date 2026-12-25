"""Authenticated draft-only decoder budget with synthetic 4K video."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import session


def until(action, seconds=50):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=action()
        if result:
            return result
        time.sleep(.05)
    raise RuntimeError("Bridge check timed out.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    media=parser.add_mutually_exclusive_group()
    media.add_argument("--fractional", action="store_true", help="Use exact 30000/1001 fps instead of the existing 60 fps fixture.")
    media.add_argument("--hevc", action="store_true", help="Use exact-average 60 fps HEVC Main 4K instead of H.264.")
    opts=parser.parse_args()
    rate="30000/1001" if opts.fractional else "60"
    with tempfile.TemporaryDirectory(prefix="sf-4k-budget-") as folder:
        tmp=Path(folder)
        project_id=str(uuid4())
        project=tmp/"data"/project_id
        project.mkdir(parents=True)
        ffmpeg=shutil.which("ffmpeg")
        encoder=(["-c:v","libx265","-preset","ultrafast","-x265-params",
                  "pools=2:frame-threads=2:log-level=error","-tag:v","hvc1","-pix_fmt","yuv420p"] if opts.hevc else
                 ["-c:v","libx264","-pix_fmt","yuv420p","-threads","3","-preset","ultrafast"])
        sp.run([ffmpeg,"-v","error","-f","lavfi","-i",
                f"color=blue:s=3840x2160:r={rate}:d=1.6,drawbox=x=1500:y=750:w=840:h=660:c=red:t=fill",
                "-an",*encoder,
                project/"screen.mov"],check=True)
        measured=sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                                  "stream=avg_frame_rate","-of","default=nw=1:nk=1",project/"screen.mov"],text=True)
        assert Fraction(measured.strip())==Fraction(rate), measured
        if opts.hevc:
            props=json.loads(sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                 "stream=codec_name,profile,pix_fmt,width,height,coded_width,coded_height",
                 "-of","json",project/"screen.mov"],text=True))["streams"][0]
            assert props=={"codec_name":"hevc","profile":"Main","pix_fmt":"yuv420p",
                           "width":3840,"height":2160,"coded_width":3840,"coded_height":2160},props
        spec={"screen":"screen.mov","duration":1.6,"segments":[{"start":.2,"end":1.4,"rate":1}],
              "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}
        (project/"project.json").write_text(json.dumps(spec))
        wrapper=tmp/"ffmpeg-log"
        wrapper.write_text("#!"+sys.executable+"\nimport json,os,sys\n"
                           +"if '-/filter_complex' in sys.argv: print(json.dumps(sys.argv[1:]),file=open(os.environ['SF_CALLS'],'a'))\n"
                           +"os.execv("+repr(ffmpeg)+","+repr([ffmpeg])+"+sys.argv[1:])\n")
        wrapper.chmod(0o700)
        log=tmp/"args"
        sock=socket.socket()
        with sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        token=secrets.token_hex(32)
        env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
             "STILLFRAME_DATA":str(project.parent),"STILLFRAME_PYTHON":sys.executable,
             "STILLFRAME_FFMPEG":str(wrapper),"SF_CALLS":str(log),"STILLFRAME_LIMIT_DRAFT_DECODER":"1"}
        bridge=sp.Popen(["node",ROOT/"bridge.mjs"],cwd=ROOT,env=env)
        def api(route,payload=None):
            req=Request(base+"/api/"+route,data=None if payload is None else json.dumps(payload).encode(),
                        headers={"X-Stillframe":token,"Content-Type":"application/json"})
            with urlopen(req,timeout=3) as r:
                return json.load(r)
        def online():
            try:
                return api("status")
            except URLError:
                return False
        def finished(kind):
            def check():
                job=api("status")[kind]
                assert job["state"]!="error",job
                return job if job["state"]=="done" else False
            return until(check)
        def fetch(info,name):
            path=tmp/(name+".mp4")
            with urlopen(info["url"],timeout=3) as res:
                path.write_bytes(res.read())
            return path
        def center(path):
            pixels=sp.check_output([ffmpeg,"-v","error","-i",path,"-frames:v","1",
                                    "-threads","1","-f","rawvideo","-pix_fmt","rgb24","-"])
            return tuple(pixels[(180*640+320)*3:(180*640+321)*3])
        def digest(path):
            return sp.check_output([ffmpeg,"-v","error","-i",path,"-map","0:v:0","-f","framemd5","-"])
        try:
            until(online)
            api("open",{"id":project_id})
            size={"width":640,"height":360,"fps":30}
            api("preview",size)
            first=finished("preview")
            preview=fetch(first,"draft4k")
            red=center(preview)
            assert red[0]>175 and max(red[1:])<55,red
            api("export",{**size,"kind":"mp4","quality":"draft"})
            exported=finished("export")
            assert digest(Path(exported["path"]))==digest(preview)
            masked={**spec,"masks":[{"start":.15,"end":1.41,"kind":"solid","color":"#000000",
                                     "x":.42,"y":.37,"width":.16,"height":.26}]}
            api("project",{"projectId":project_id,"project":masked})
            try:
                with urlopen(first["url"],timeout=3):
                    raise AssertionError("Invalidated draft remained available.")
            except HTTPError as e:
                assert e.code==404
            api("preview",size)
            masked_movie=fetch(finished("preview"),"masked4k")
            assert max(center(masked_movie))<45,center(masked_movie)
            draft, export, masked_args=(json.loads(x) for x in log.read_text().splitlines())
            assert draft.count("-threads:v")==1 and draft.index("-threads:v")<draft.index("-i")
            assert draft[draft.index("-threads:v")+1]=="4"
            assert "-threads:v" not in export and "-threads:v" not in masked_args
            print("PASS: authenticated 4K screen decoder budget stays draft-only, with exact MP4 parity and masked draft invalidation.")
        finally:
            session.stop(bridge,10)

if __name__=="__main__":
    main()
