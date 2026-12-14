"""Compare 96 transparent same-speed splits without changing decoded video."""
from pathlib import Path
from statistics import median
import hashlib,json,subprocess as sp,sys,tempfile,time
ROOT=Path(__file__).resolve().parents[1]
base=Path(sys.argv[1]).resolve()
def cmd(*parts):
    return sp.check_output(list(map(str,parts)),stderr=sp.PIPE,timeout=120)
def ff(*parts):
    return cmd("ffmpeg","-nostdin","-loglevel","error","-y",*parts)
def sig(path,which):
    return hashlib.sha256(ff("-i",path,"-map",which,"-f","framemd5" if which=="0:v:0" else "s32le","-")).hexdigest()
with tempfile.TemporaryDirectory(prefix="sf-transparent-split-") as folder:
    work=Path(folder)
    ff("-f","lavfi","-i","testsrc2=s=160x90:r=30:d=12","-f","lavfi","-i",
        "aevalsrc='0.15*sin(2*PI*(997*t+11*t*t))*lt(mod(t,0.67),0.19)':s=48000:d=12",
        "-c:v","libx264","-threads","2","-preset","ultrafast","-c:a","pcm_s16le",work/"screen.mov")
    ff("-f","lavfi","-i","aevalsrc='0.13*sin(2*PI*(1130*t+37*t*t))*lt(mod(t+0.21,0.47),0.15)':s=48000:d=12",
       "-c:a","pcm_s16le",work/"mic.mov")
    data={"screen":"screen.mov","mic":"mic.mov","duration":12,
          "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False},
          "segments":[{"start":i/8,"end":(i+1)/8,"rate":.5} for i in range(96)]}
    project=work/"project.json"
    def render(root,name,segments):
        project.write_text(json.dumps({**data,"segments":segments}))
        out=work/(name+".mp4")
        t=time.monotonic()
        cmd(sys.executable,"-B",root/"Render/render.py","--project",project,"--output",out,
            "--width","160","--height","90","--fps","30","--preview-job")
        return out,time.monotonic()-t
    original,_=render(base,"reference",[{"start":0,"end":12,"rate":.5}])
    reference=sig(original,"0:a:0")
    times=[[],[]]
    for i in range(5):
        outputs={}
        for k in (range(2) if i%2==0 else reversed(range(2))):
            outputs[k],elapsed=render([base,ROOT][k],f"{k}-{i}",data["segments"])
            times[k].append(elapsed)
        vids=[ff("-i",outputs[k],"-map","0:v:0","-fps_mode","passthrough","-f","framemd5","-").splitlines() for k in (0,1)]
        ais=[sig(outputs[k],"0:a:0")==reference for k in (0,1)]
        print("audio matches single interval",i,ais,flush=True)
        whole=ff("-i",original,"-map","0:v:0","-fps_mode","passthrough","-f","framemd5","-").splitlines()
        assert vids[1]==whole,i
        assert sig(outputs[1],"0:a:0")==reference
        assert sig(outputs[0],"0:a:0")!=reference
    print("96 adjacent seams at 0.5×: identical decoded video; candidate PCM exactly equals unsplit.",flush=True)
    print("render wall seconds",[[round(t,3) for t in row] for row in times],"median",[round(median(row),3) for row in times],flush=True)
