"""Compare the draft screen decoder budget with auto, on synthetic Linux media."""
import argparse
from pathlib import Path
import importlib.util
import json
import os
import shutil
import statistics
import subprocess as sp
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
def import_local(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/"tests"/file)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
av=import_local("av","check-av-draft-seek.py")
ingredients=import_local("ingredients","benchmark-draft-ingredients.py")
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("1080p60_fixture",type=Path,help="Path to a synthetic H.264 1080p60 clip, exactly 60 seconds.")
cli.add_argument("--rounds",type=int,default=4)
cli.add_argument("--only",choices=["1080p60-late","4K60-early","4K30-early"])
opts=cli.parse_args()
source=getattr(opts,"1080p60_fixture").resolve()
if not 1<=opts.rounds<=10:
    cli.error("Rounds must be between 1 and 10.")

with tempfile.TemporaryDirectory(prefix="stillframe-decoder-study-") as d:
    root=Path(d)
    profiles = [("1080p60-late",60,source),("4K60-early",7,root/"4k.mp4")]
    # Explicit opt-in keeps the existing default benchmark workload unchanged.
    if opts.only == "4K30-early":
        profiles = [("4K30-early",7,root/"4k30.mp4")]
    for name,length,profile in profiles:
        if opts.only and name!=opts.only:
            continue
        work=root/name
        work.mkdir()
        if profile!=source:
            transform = "scale=3840:2160:flags=neighbor"
            if name == "4K30-early":
                transform = "fps=30," + transform
            ingredients.ffmpeg("-i",source,"-t","7","-vf",transform,
                               "-an","-c:v","libx264","-preset","ultrafast","-threads","4",
                               "-x264-params","bframes=3:open-gop=0:keyint=60","-pix_fmt","yuv420p",profile)
        ingredients.prepare(work,profile,length)
        clips=((42.113,44.426,1),(50.013,52.087,1.25),(55.311,57.113,.75)) if length==60 else ((.211,1.722,1),(2.931,4.679,1.25))
        project={"screen":"with-system.mov","mic":"mic.m4a","camera":"camera.mov",
                 "duration":length,"style":{"aspect":"source","padding":0,"cornerRadius":0,
                 "showCursor":False,"showClicks":False,"cameraShape":"square",
                 "cameraScale":.25,"cameraPosition":"top-left"},
                 "segments":[{"start":a,"end":b,"rate":r} for a,b,r in clips]}
        snapshot=work/"spec.json"
        snapshot.write_text(json.dumps(project))
        out=work/"preview.mp4"
        calls=work/"calls.jsonl"
        wrapper=work/"ffmpeg-wrapper"
        wrapper.write_text("#!"+sys.executable+"\nimport json,os,sys\n"
            +"if '-/filter_complex' in sys.argv: print(json.dumps(sys.argv[1:]),file=open(os.environ['SF_CALLS'],'a'))\n"
            +"os.execv("+repr(shutil.which("ffmpeg"))+","+repr([shutil.which("ffmpeg")])+"+sys.argv[1:])\n")
        wrapper.chmod(0o700)
        modes=[0,4]
        measurements={i:[] for i in modes}
        signature=None
        for i in range(opts.rounds):
            for mode in (modes if i%2==0 else modes[::-1]):
                out.unlink(missing_ok=True)
                report=work/"report.json"
                log=work/"stderr"
                calls.unlink(missing_ok=True)
                env={**os.environ,"STILLFRAME_LIMIT_DRAFT_DECODER":"1" if mode else "0",
                     "STILLFRAME_FFMPEG":str(wrapper),"SF_CALLS":str(calls)}
                args=[sys.executable,"-B",str(ROOT/"Render/render.py"),"--preview-job","--quality","draft",
                      "--project",str(snapshot),"--output",str(out),"--fps","30","--width","640","--height","360"]
                acts=[(os.POSIX_SPAWN_OPEN,fd,str(f),os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600) for fd,f in [(1,report),(2,log)]]
                start=time.monotonic()
                pid=os.posix_spawn(args[0],args,env,file_actions=acts)
                _,status,r=os.wait4(pid,0)
                values=(time.monotonic()-start,r.ru_utime+r.ru_stime,r.ru_maxrss/1024)
                assert not status, log.read_text()
                assert json.loads(report.read_text())["audio"]
                argv,=[json.loads(x) for x in calls.read_text().splitlines()]
                assert ("-noaccurate_seek" in argv)==(length==60),(name,mode,argv)
                if mode and name in ("4K60-early","4K30-early"):
                    assert argv.count("-threads:v")==1
                    at=argv.index("-threads:v")
                    assert argv[at+1]==str(mode) and at<argv.index("-i")
                else:
                    assert "-threads:v" not in argv
                actual=av.decode(out)
                if signature is None:
                    signature=actual
                assert actual==signature,(name,mode,[a==b for a,b in zip(actual,signature)])
                measurements[mode].append(values)
                print(json.dumps({"case":name,"round":i,"threads":mode,"wallCpuRss":values}),flush=True)
        frames=len([x for x in signature[0].splitlines() if not x.startswith(b"#")])
        summary={k:[round(statistics.median(x),3) for x in zip(*rows)] for k,rows in measurements.items()}
        print("SUMMARY",name,frames,len(signature[1]),summary,flush=True)
