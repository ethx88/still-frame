"""Verify a rejected fast attempt cannot publish a partial draft."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = r'''
import json, os, sys, time
from pathlib import Path

args = sys.argv[1:]
if "showinfo" in args:
    if os.environ["MODE"] == "unverified":
        print("config in time_base: 1/60", file=sys.stderr)
        print("n: 0 pts: 597 iskey:1 type:I", file=sys.stderr)
        sys.exit(0)
    ffmpeg = os.environ["REAL_FFMPEG"]
    os.execv(ffmpeg,[ffmpeg,*args])
fast = "-noaccurate_seek" in args
path = Path(args[-1])
mode = os.environ["MODE"]
log = Path(os.environ["ATTEMPTS"])
previous = Path(os.environ["PREVIOUS"])
with log.open("a") as f:
    print(json.dumps({"fast":fast,"staging":str(path.parent),
                      "preserved":previous.read_bytes()==Path(os.environ["EXPECTED"]).read_bytes(),
                      "siblingTemps":sorted(str(x) for x in path.parent.parent.glob(".stillframe-*"))}),file=f)
if fast or mode == "fail-both":
    path.write_bytes(Path(os.environ["EXPECTED"]).read_bytes() if mode == "truncated" else b"FAILED PARTIAL OUTPUT")
    (log.parent/"partial-ready").touch()
    if mode == "cancel" and fast:
        time.sleep(20)
    sys.exit(0 if mode in {"invalid","truncated"} and fast else 9)
ffmpeg = os.environ["REAL_FFMPEG"]
os.execv(ffmpeg,[ffmpeg,*args])
'''


def decoded(path,av):
    picture=sp.check_output(["ffmpeg","-v","error","-i",path,"-map","0:v:0","-fps_mode","passthrough",
                            "-c:v","rawvideo","-threads","1","-f","framehash","-"])
    audio=sp.check_output(["ffmpeg","-v","error","-i",path,"-map","0:a:0","-f","s32le","-"]) if av else b""
    return picture,audio


def run():
    av="--av" in sys.argv[1:]
    with TemporaryDirectory(prefix="stillframe-draft-fallback-") as folder:
        work=Path(folder)
        ffmpeg=shutil.which("ffmpeg")
        wrapper=work/"ffmpeg-wrapper"
        wrapper.write_text("#!"+sys.executable+"\n"+WRAPPER)
        wrapper.chmod(0o700)
        sp.run([ffmpeg,"-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=60:d=24",
                *(["-f","lavfi","-i","sine=f=997:r=48000:d=24","-c:a","aac"] if av else []),
                "-c:v","libx264","-pix_fmt","yuv420p","-threads","2",work/"screen.mp4"],check=True)
        project=work/"project.json"
        spec={"screen":"screen.mp4","duration":24,"style":{"padding":0,"cornerRadius":0,
                "showCursor":False,"showClicks":False},"segments":[{"start":20.2,"end":21.8,"rate":1}]}
        if av:
            sp.run([ffmpeg,"-v","error","-f","lavfi","-i","sine=f=1703:r=48000:d=23.8",
                    "-c:a","aac",work/"mic.m4a"],check=True)
            spec["mic"]="mic.m4a"
        baseline_env={**os.environ,"STILLFRAME_FAST_DRAFT":"0"}
        def command(out):
            return [sys.executable,"-B",str(ROOT/"Render/render.py"),"--project",str(project),
                    "--output",str(out),"--quality","draft","--preview-job","--width","320","--height","180",
                    "--fps","60","--progress"]
        expected, previous=work/"expected.mp4",work/"previous.mp4"
        project.write_text(json.dumps(spec))
        sp.run(command(expected),env=baseline_env,check=True,capture_output=True)
        spec["segments"]=[{"start":1,"end":2,"rate":1}]
        project.write_text(json.dumps(spec))
        sp.run(command(previous),env=baseline_env,check=True,capture_output=True)
        before=previous.read_bytes()
        previous_copy=work/"previous-copy.mp4"
        previous_copy.write_bytes(before)
        spec["segments"]=[{"start":20.2,"end":21.8,"rate":1}]
        project.write_text(json.dumps(spec))
        frames_before=decoded(previous,av)
        frames_expected=decoded(expected,av)
        assert frames_before!=frames_expected
        for mode, returncode in (("recover",0),("invalid",0),("truncated",0),("fail-both",1),("cancel",130),("unverified",0)):
            previous.write_bytes(before)
            log=work/"attempts.ndjson"
            ready=work/"partial-ready"
            log.unlink(missing_ok=True)
            ready.unlink(missing_ok=True)
            env={**os.environ,"REAL_FFMPEG":ffmpeg,"STILLFRAME_FFMPEG":str(wrapper),
                  "MODE":mode,"ATTEMPTS":str(log),"STILLFRAME_FAST_DRAFT":"1",
                 "EXPECTED":str(previous_copy),"PREVIOUS":str(previous)}
            env.pop("STILLFRAME_FAST_DRAFT_AUDIO",None)
            with sp.Popen(command(previous),env=env,stdout=sp.PIPE,stderr=sp.PIPE) as proc:
                try:
                    if mode=="cancel":
                        for _ in range(250):
                            if ready.exists():
                                break
                            time.sleep(.02)
                        else:
                            raise RuntimeError("Injected fast attempt never staged its partial file.")
                        assert previous.read_bytes()==before
                        proc.terminate()
                    stdout,stderr=proc.communicate(timeout=30)
                    assert proc.returncode==returncode,(mode,proc.returncode,stderr)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
            attempts=[json.loads(line) for line in log.read_text().splitlines()]
            expected_route={"cancel":[True], "unverified":[False]}.get(mode,[True,False])
            assert [x["fast"] for x in attempts]==expected_route,attempts
            assert all(x["preserved"] and x["siblingTemps"]==[x["staging"]] for x in attempts),attempts
            assert len({a["staging"] for a in attempts})==len(attempts)
            assert not list(work.glob(".stillframe-*"))
            if returncode==0:
                assert decoded(previous,av)==frames_expected
                assert json.loads(stdout.splitlines()[-1])["output"]==str(previous)
            else:
                assert previous.read_bytes()==before
                if mode=="cancel":
                    assert not stdout
                assert not any("output" in json.loads(line) for line in stdout.splitlines())
            print(f"{mode}: {len(attempts)} attempt(s), prior preserved until valid replacement",flush=True)


if __name__=="__main__":
    run()
