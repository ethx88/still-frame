"""Profile synthetic long-project draft cost by track. Not a Mac capture benchmark."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
STYLE = {"padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}


def ffmpeg(*args):
    sp.run(["ffmpeg","-v","error","-nostdin",*args],check=True)


def prepare(work, source, length):
    shutil.copyfile(source, work/"screen.mp4")
    ffmpeg("-i", work/"screen.mp4","-f","lavfi","-i",f"sine=f=997:r=48000:d={length}",
           "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac",
           "-t",str(length),work/"with-system.mov")
    ffmpeg("-f","lavfi","-i",f"sine=f=1703:r=48000:d={length}",
           "-c:a","aac",work/"mic.m4a")
    # Generate one GOP for camera imagery, then repeat it losslessly.
    ffmpeg("-f","lavfi","-i","testsrc2=s=320x180:r=30:d=2","-c:v","libx264",
           "-g","60","-threads","2",work/"camera-cycle.mov")
    ffmpeg("-stream_loop","-1","-i",work/"camera-cycle.mov","-c","copy",
           "-t",str(length),work/"camera.mov")


def project_for(case, start, seconds, duration):
    system=case in {"system","av","all"}
    mic=case in {"av","all"}
    camera=case in {"camera","all"}
    mask=case in {"mask","all"}
    spec={"screen":"with-system.mov" if system else "screen.mp4",
          "duration":duration,"segments":[{"start":start,"end":start+seconds,"rate":1}],
          "style":STYLE}
    if mic:
        spec["mic"]="mic.m4a"
    if camera:
        spec["camera"]="camera.mov"
    if mask:
        spec["masks"]=[{"start":start,"end":start+seconds,"x":.23,"y":.17,
                        "width":.3,"height":.25,"kind":"solid","color":"#171717"}]
    return spec, system or mic


def bench(work, case, start, seconds, length):
    spec, audio=project_for(case,start,seconds,length)
    snapshot,out,report=[work/("job."+suffix) for suffix in ("json","mp4","log")]
    snapshot.write_text(json.dumps(spec))
    cmd=[sys.executable,"-B",str(ROOT/"Render/render.py"),"--project",str(snapshot),"--output",str(out),
         "--width","960","--height","540","--fps","30","--quality","draft","--preview-job"]
    env={**os.environ,"STILLFRAME_FAST_DRAFT":"0"}
    actions=[(os.POSIX_SPAWN_OPEN,1,str(report),os.O_CREAT | os.O_TRUNC | os.O_WRONLY,0o600)]
    t=time.monotonic()
    pid=os.posix_spawn(cmd[0],cmd,env,file_actions=actions)
    _,status,resources=os.wait4(pid,0)
    wall=time.monotonic()-t
    if status:
        raise RuntimeError(f"{case} rendering failed: {report.read_text()}")
    result=json.loads(report.read_text())
    assert result["frames"]==seconds*30 and result["audio"]==audio,result
    # Check actual decoded timestamps and stream types independently of our output report.
    raw=sp.check_output(["ffprobe","-v","error","-show_frames","-show_streams",
                         "-show_entries","frame=media_type,best_effort_timestamp:stream=codec_type,time_base",
                         "-of","json",out])
    actual=json.loads(raw)
    streams={s["codec_type"]:s for s in actual["streams"]}
    unit=Fraction(streams["video"]["time_base"])
    pts=[f["best_effort_timestamp"]*unit for f in actual["frames"] if f["media_type"]=="video"]
    assert pts==[Fraction(i,30) for i in range(seconds*30)]
    assert ("audio" in streams)==audio
    return {"wallSeconds":round(wall,3),"cpuSeconds":round(resources.ru_utime+resources.ru_stime,3),
            "maxProcessRSSMiB":round(resources.ru_maxrss/(1024 if sys.platform=="linux" else 1024**2),3)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("synthetic_source",type=Path)
    p.add_argument("--early",type=int,default=12)
    p.add_argument("--late",type=int,default=552)
    p.add_argument("--seconds",type=int,default=6)
    p.add_argument("--repeats",type=int,default=2)
    a=p.parse_args()
    length=int(float(sp.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                                      "-of","csv=p=0",a.synthetic_source],text=True)))
    if not 0<=a.early<a.late<a.late+a.seconds<=length or not 1<=a.repeats<=6:
        p.error("Invalid edit range or repeat count.")
    cases=("screen","system","av","camera","mask","all")
    with TemporaryDirectory(prefix="stillframe-draft-ingredients-") as folder:
        work=Path(folder)
        prepare(work,a.synthetic_source,length)
        result={loc:{case:[] for case in cases} for loc in ("early","late")}
        for loc,start,n in [("early",a.early,1),("late",a.late,a.repeats)]:
            for i in range(n):
                for case in cases[::(-1 if i%2 else 1)]:
                    row=bench(work,case,start,a.seconds,length)
                    result[loc][case].append(row)
                    print(json.dumps({"location":loc,"track":case,"trial":i+1,**row}),flush=True)
        print(json.dumps({loc:{case:{k:round(statistics.median(r[k] for r in rows),3) for k in rows[0]}
                              for case,rows in group.items()} for loc,group in result.items()},indent=2))


if __name__=="__main__":
    main()
