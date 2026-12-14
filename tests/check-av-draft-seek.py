"""Differential of late draft optimization, including decoded audio PCM and time."""
import argparse
import importlib.util
import json
import os
import shlex
from pathlib import Path
import shutil
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Render"))
from test_av_sync import decoded_clock, tone_events  # decoded clocks, not packet clocks
from test_render import ffmpeg


def imported(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/"tests"/file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def decode(path, expect_audio=True):
    hashes=ffmpeg("-i",path,"-map","0:v:0","-fps_mode","passthrough","-c:v","rawvideo","-threads","1",
                  "-f","framehash","-")
    if not expect_audio:
        return hashes, b"", []
    audio=ffmpeg("-i",path,"-map","0:a:0","-c:a","pcm_s32le","-f","s32le","-")
    return hashes, audio, decoded_clock(path,"a:0")


def compare(work, name, spec, dims, fps, repeats=1, eligible=True, mark=None, camera=False, audio=True, disabled=None, baseline_all=False):
    snapshot=work/"render-spec.json"
    snapshot.write_text(json.dumps(spec))
    measurements={k:[] for k in ("baseline","candidate")}
    for i in range(repeats):
        signature={}
        for mode in list(measurements)[::(-1 if i%2 else 1)]:
            out=work/f"{mode}.mp4"
            report=work/"report.json"
            calls=work/"calls.log"
            calls.unlink(missing_ok=True)
            env={**os.environ,
                 "STILLFRAME_FAST_DRAFT":"1","STILLFRAME_FFMPEG":str(work/"ffmpeg-log"),
                 "DRAFT_CALLS":str(calls)}
            for feature in ("AUDIO","CAMERA"):
                env.pop("STILLFRAME_FAST_DRAFT_"+feature,None)
            if mode=="baseline":
                if baseline_all:
                    env["STILLFRAME_FAST_DRAFT"]="0"
                else:
                    env["STILLFRAME_FAST_DRAFT_"+("CAMERA" if camera else "AUDIO")]="0"
            elif disabled:
                env["STILLFRAME_FAST_DRAFT_"+disabled]="0"
            args=[sys.executable,"-B",str(ROOT/"Render/render.py"),"--preview-job","--quality","draft",
                  "--project",str(snapshot),"--output",str(out),"--fps",str(fps),
                  "--width",str(dims[0]),"--height",str(dims[1])]
            actions=[(os.POSIX_SPAWN_OPEN,1,str(report),os.O_CREAT | os.O_TRUNC | os.O_WRONLY,0o600)]
            t=time.monotonic()
            pid=os.posix_spawn(args[0],args,env,file_actions=actions)
            _,status,r=os.wait4(pid,0)
            measurements[mode].append([time.monotonic()-t,r.ru_utime+r.ru_stime,
                                      r.ru_maxrss/(1024 if sys.platform=="linux" else 1024**2)])
            assert not status and json.loads(report.read_text())["audio"] == audio, (name,mode)
            renders=[ln for ln in calls.read_text().splitlines() if "-/filter_complex" in ln]
            assert len(renders)==1, (name,mode,renders)
            assert ("-noaccurate_seek" in renders[0]) == (mode=="candidate" and eligible), (name,mode,renders)
            if mode=="candidate" and eligible:
                argv=shlex.split(renders[0])
                assert argv.count("-noaccurate_seek")==1 and argv.count("-ss")==1
                first_input=argv.index("-i")
                assert argv.index("-noaccurate_seek")<first_input
                assert Path(argv[first_input+1]).name==spec["screen"], (name,argv)
            signature[mode]=decode(out,audio)
            if mark and i==0:
                tones=tone_events(out,mark)
                assert all(v for v in tones),(name,mode,tones)
        a,b=signature.values()
        comparisons=[x==y for x,y in zip(a,b)]
        if comparisons!=[True,True,True]:
            print(json.dumps({"case":name,"framesPCMclock":comparisons,
                              "pcmBytes":[len(x[1]) for x in (a,b)]}),flush=True)
            return False
    summary={k:[round(statistics.median(x),3) for x in zip(*v)] for k,v in measurements.items()}
    print(json.dumps({"case":name,"fps":fps,"repeats":repeats,"seek":eligible,
                      "videoFrames":len([ln for ln in a[0].splitlines() if not ln.startswith(b"#")]),
                      "pcmBytes":len(a[1]),"mediansWallCPUandRSS":summary}),flush=True)
    return True


def short_fixture(work, late_hd=False):
    shift = 20 if late_hd else 0
    duration = 34 + shift
    source=work/"vfr-source.mp4"
    video=(f"testsrc2=s=320x180:r=60:d={duration},"
           f"select='not(eq(mod(n,11),1))*not(between(t,{24.1+shift},{24.4+shift}))'")
    if late_hd:
        video += ",scale=1920:1080:flags=neighbor"
    common=["-f","lavfi","-i",video,"-c:v","libx264","-preset","ultrafast" if late_hd else "fast","-threads","3" if late_hd else "2",
            "-x264-params","open-gop=0:bframes=3:b-adapt=0:keyint=60:min-keyint=60:scenecut=0",
            "-fps_mode","vfr"]
    ffmpeg(*common,source)
    def burst(freq, marks):
        gate="+".join(f"between(t,{t:.3f},{t+.51:.3f})" for t in marks)
        return f"aevalsrc='0.2*sin(2*PI*{freq}*t)*({gate})':s=48000:d={duration}"
    for offset in (0,.137):
        movie=work/f"screen-{offset}.mov"
        ffmpeg("-i",source,"-f","lavfi","-itsoffset",str(offset),"-i",
               burst(997,[t+shift-offset for t in (20.45,24.65,26.6)]),
               "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","pcm_s16le",movie)
        assert abs(float(decoded_clock(movie,"a:0")[0][0])-offset) < .001
    mic=work/"offset-mic.mov"
    ffmpeg("-f","lavfi","-itsoffset","0.25","-i",
           burst(1703,[t+shift-.25 for t in (20.63,24.83,26.78)]),"-c:a","pcm_s16le",mic)
    assert decoded_clock(mic,"a:0")[0][0]>0
    return mic


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--long-source",type=Path)
    p.add_argument("--long-repeats",type=int,default=3)
    a=p.parse_args()
    bench=imported("ingredient_benchmark","benchmark-draft-ingredients.py")
    with TemporaryDirectory(prefix="stillframe-draft-av-seek-") as folder:
        work=Path(folder)
        wrap=work/"ffmpeg-log"
        wrap.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$DRAFT_CALLS\"\nexec "+
                       __import__("shlex").quote(shutil.which("ffmpeg"))+' "$@"\n')
        wrap.chmod(0o700)
        mic=short_fixture(work)
        ok=True
        for offset in (0,.137):
            for start,rate,fps in ((20.013,1,30),(24.099,.5,60),(26.019,2,60)):
                project={"screen":f"screen-{offset}.mov","mic":mic.name,"duration":34,"style":bench.STYLE,
                         "segments":[{"start":start,"end":start+1.8,"rate":rate}]}
                ok=compare(work,f"vfr-{offset}-{start}",project,(320,180),fps,mark=[997,1703]) and ok
        project={"screen":"vfr-source.mp4","mic":mic.name,"duration":34,"style":bench.STYLE,
                 "segments":[{"start":26.019,"end":27.219,"rate":1}]}
        ok=compare(work,"mic-only",project,(320,180),30,mark=[1703]) and ok
        if a.long_source:
            bench.prepare(work,a.long_source,600)
            project,_=bench.project_for("av",552,6,600)
            ok=compare(work,"long-screen-system-mic",project,(960,540),30,a.long_repeats,
                       mark=[997,1703]) and ok
    if not ok:
        sys.exit("The fast candidate differed from baseline.")


if __name__=="__main__":
    main()
