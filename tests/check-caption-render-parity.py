"""Decode matching outputs for a synthetic timeline with dense Vietnamese cues."""
from pathlib import Path
from statistics import median
import hashlib,json,random,subprocess as sp,sys,tempfile,time
ROOT=Path(__file__).resolve().parents[1]
roots=[Path(sys.argv[1]).resolve(),ROOT]
def ff(*args):
    return sp.check_output(["ffmpeg","-nostdin","-loglevel","error","-y",*map(str,args)],stderr=sp.PIPE,timeout=120)
def signatures(p):
    data=(ff("-i",p,"-map","0:v:0","-f","framemd5","-"),ff("-i",p,"-map","0:a:0","-f","s32le","-"))
    return hashlib.sha256(data[0]).digest(),hashlib.sha256(data[1]).digest(),len(data[0].splitlines())-10
with tempfile.TemporaryDirectory(prefix="sf-caption-render-") as tmp:
    work=Path(tmp)
    ff("-f","lavfi","-i","testsrc2=s=192x108:r=30:d=48","-f","lavfi","-i","sine=f=997:d=48",
       "-c:v","libx264","-threads","2","-preset","ultrafast","-c:a","aac",work/"screen.mov")
    cs=[{"start":i/2,"end":i/2+.2,"rate":[1,2,.5,1.5][i%4]} for i in range(96)]
    rows=[]
    for i in range(480):
        a=min(47.96,i/10+.013)
        b=min(48,a+[.03,.07,.11,.24][i%4])
        rows.append({"start":a,"end":b,"text":f"Ghi chú {i}\nCảnh tiếp {{mẫu}}"})
    random.Random(911).shuffle(rows)
    data={"screen":"screen.mov","duration":48,"segments":cs,"captions":rows,
          "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}
    path=work/"project.json";path.write_text(json.dumps(data,ensure_ascii=False))
    for preview in [True,False]:
        hashed={}; times=[]
        for i,root in enumerate(roots):
            dest=work/f"{preview}-{i}.mp4";t=time.monotonic()
            sp.run([sys.executable,str(root/"Render/render.py"),"--project",str(path),"--output",str(dest),
                "--width","192","--height","108","--fps","30",*(["--preview-job"] if preview else [])],check=True,timeout=150)
            times.append(time.monotonic()-t)
            hashed[i]=signatures(dest)
        assert hashed[0]==hashed[1]
        print("preview" if preview else "export","exact decoded frames, timing and audio",[round(x,3) for x in times],flush=True)
