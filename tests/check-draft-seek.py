"""Isolated differential harness: fast draft must match the sequential render."""
import argparse
import json
from pathlib import Path
import os
import shlex
import shutil
import statistics
import subprocess as sp
import sys
import time
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
STYLE = {"padding": 0, "cornerRadius": 0, "showCursor": False, "showClicks": False}


def hashes(movie):
    cmd = ["ffmpeg","-v","error","-i",movie,"-map","0:v:0","-fps_mode","passthrough",
           "-c:v","rawvideo","-threads","1","-f","framehash","-"]
    return [ln.split(",")[1:] for ln in sp.check_output(cmd,text=True).splitlines()
            if ln and not ln.startswith("#")]


def compare(work, source, duration, start, end, rate, fps, size=(320,180),
            repeats=1, extra=None, eligible=True):
    snapshot = work/"spec.json"
    snapshot.write_text(json.dumps({"screen":source.name,"duration":duration,"style":STYLE,
                                     "segments":[{"start":start,"end":end,"rate":rate}], **(extra or {})}))
    rows = {"sequential":[],"seek":[]}
    total = round((end-start)/rate*fps)
    for iteration in range(repeats):
        decoded = {}
        for mode in list(rows)[::(-1 if iteration%2 else 1)]:
            video, info, calls = [work/f'{mode}{suffix}' for suffix in (".mp4",".json",".log")]
            calls.unlink(missing_ok=True)
            env = {**os.environ,"STILLFRAME_FAST_DRAFT":str(int(mode=="seek")), "STILLFRAME_FAST_DRAFT_AUDIO":"0",
                   "STILLFRAME_FFMPEG":str(work/"log-ffmpeg"),"DRAFT_CALLS":str(calls)}
            cmd = [sys.executable, "-B", str(ROOT/"Render/render.py"), "--project", str(snapshot),
                   "--output", str(video),"--quality","draft","--preview-job","--fps",str(fps),
                   "--width",str(size[0]),"--height",str(size[1])]
            actions = [(os.POSIX_SPAWN_OPEN,1,str(info),os.O_CREAT | os.O_TRUNC | os.O_WRONLY,0o600)]
            t = time.monotonic()
            pid = os.posix_spawn(cmd[0],cmd,env,file_actions=actions)
            _, status, usage = os.wait4(pid,0)
            rows[mode].append([time.monotonic()-t,usage.ru_utime+usage.ru_stime,
                               usage.ru_maxrss/(1024 if sys.platform=='linux' else 1024**2)])
            did_seek = any('-noaccurate_seek' in ln and '-/filter_complex' in ln
                           for ln in calls.read_text().splitlines())
            assert bool(mode=="seek" and eligible)==did_seek,(mode,source,start,calls.read_text())
            if status:
                print(json.dumps({"case":source.name,"start":start,"fps":fps,
                                  "status":status,"mode":mode,"frames":0}),flush=True)
                return False
            decoded[mode] = hashes(video)
            assert len(decoded[mode]) == total, (mode,len(decoded[mode]),total)
            assert all(int(f[1])==j for j,f in enumerate(decoded[mode])), (mode,decoded[mode][:3])
        different = [i for i,(x,y) in enumerate(zip(decoded["sequential"],decoded["seek"])) if x!=y]
        if different:
            print(json.dumps({"case":source.name,"start":start,"fps":fps,
                              "differingFrameIndices":different}),flush=True)
            return False
    print(json.dumps({"case":source.name,"start":start,"fps":fps,"rate":rate,"frames":total,"seekEligible":eligible,
                      "medians":{mode:[round(statistics.median(x),3) for x in zip(*values)]
                                 for mode,values in rows.items()}}),flush=True)
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("fixture", type=Path)
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--matrix",action="store_true")
    p.add_argument("--matrix-only",action="store_true")
    a=p.parse_args()
    with TemporaryDirectory(prefix="stillframe-draft-diff-") as folder:
        work=Path(folder)
        wrapper=work/"log-ffmpeg"
        ffmpeg=shlex.quote(shutil.which("ffmpeg"))
        wrapper.write_text(f'#!/bin/sh\nprintf "%s\n" "$*" >> "$DRAFT_CALLS"\nexec {ffmpeg} "$@"\n')
        wrapper.chmod(0o700)
        source=work/"long.mp4"
        shutil.copyfile(a.fixture,source)
        ok=a.matrix_only or compare(work,source,600,552,558,1,30,(960,540),a.repeats)
        if a.matrix or a.matrix_only:
            vfr=work/"vfr.mp4"
            offset=work/"offset.mov"
            for open_gop in (0,1):
                proc=["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=480x270:r=60:d=34",
                      "-vf","select='not(between(t,23.3,24.2))*not(eq(mod(n,11),1))'", "-fps_mode","vfr",
                      "-c:v","libx264","-preset","fast","-threads","4","-x264-params",
                      f"open-gop={open_gop}:bframes=3:b-adapt=0:keyint=60:min-keyint=60:scenecut=0"]
                movie=vfr.with_name(f'vfr-{open_gop}.mp4')
                sp.run(proc+[movie],check=True)
                for start,rate in ((20.013,1),(24.099,.5),(26.019,2)):
                    ok=compare(work,movie,34,start,start+2,rate,60,eligible=(open_gop==0)) and ok
            sp.run(["ffmpeg","-v","error","-itsoffset","1.25","-i",movie,"-c","copy",offset],check=True)
            ok=compare(work,offset,34,25,27,1,60,eligible=False) and ok
            sparse=work/"wide-gap.mp4"
            sp.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=60:d=0.15",
                    "-vf","settb=1/6000,setpts='if(eq(N,0),0,if(eq(N,1),3209400,3240720+(N-2)*600))'",
                    "-c:v","libx264","-crf","0","-preset","ultrafast","-g","250","-enc_time_base:v","1/6000",
                    "-video_track_timescale","6000","-fps_mode","vfr",sparse],check=True)
            ok=compare(work,sparse,540.8,540,540.1,1,60,eligible=False) and ok
            mask={"start":24,"end":26,"x":.2,"y":.2,"width":.2,"height":.2,"kind":"solid","color":"#19233B"}
            ok=compare(work,movie,34,24,26,1,30,extra={"masks":[mask]},eligible=False) and ok
            bundled=work/"with-system-audio.mov"
            sp.run(["ffmpeg","-v","error","-i",movie,"-f","lavfi","-i","sine=frequency=997:duration=34",
                    "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac",bundled],check=True)
            ok=compare(work,bundled,34,24,26,1,30,eligible=False) and ok
            cam=work/"webcam.mp4"
            shutil.copyfile(movie,cam)
            ok=compare(work,movie,34,24,26,1,30,extra={"camera":cam.name},eligible=False) and ok
        if not ok:
            sys.exit("A candidate result differs from the sequential reference.")


if __name__=="__main__":
    main()
