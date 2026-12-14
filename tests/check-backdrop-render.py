"""Verify that faster backdrop creation does not change decoded exports."""
from pathlib import Path
from statistics import median
import hashlib,json,subprocess as sp,sys,tempfile,time
ROOT=Path(__file__).resolve().parents[1]
baseline=Path(sys.argv[1]).resolve()
roots=[baseline,ROOT]
def ff(*args):
    return sp.check_output(["ffmpeg","-nostdin","-loglevel","error","-y",*map(str,args)],stderr=sp.PIPE,timeout=120)
def signatures(p):
    return [hashlib.sha256(x).hexdigest() for x in (
        ff("-i",p,"-map","0:v:0","-f","framemd5","-"),
        ff("-i",p,"-map","0:a:0","-f","s32le","-"))]
with tempfile.TemporaryDirectory(prefix="sf-backdrop-render-") as tmp:
    work=Path(tmp)
    ff("-f","lavfi","-i","testsrc2=s=320x180:r=60:d=2","-f","lavfi","-i","sine=f=997:d=2",
       "-c:v","libx264","-threads","1","-c:a","aac",work/"screen.mov")
    project=work/"project.json"
    cases=[("flat","16:9",640,360,None,False,5),("shadow","16:9",640,360,None,True,5),
           ("portrait","9:16",360,640,"#6357A9",True,1),("square","1:1",512,512,"#FF7357",False,1)]
    for name,aspect,w,h,gradient,shadow,rounds in cases:
        style={"aspect":aspect,"padding":.086,"cornerRadius":16,"background":"#19253D",
               "shadow":shadow,"showClicks":False,"showCursor":False}
        if gradient is not None:style["backgroundGradient"]=gradient
        project.write_text(json.dumps({"screen":"screen.mov","duration":2,"segments":[{"start":.2,"end":1.7,"rate":1}],
                                       "style":style}))
        def render(k,i,preview):
            p=work/f"{name}-{k}-{i}-{preview}.mp4"
            t=time.monotonic()
            sp.run([sys.executable,str(roots[k]/"Render/render.py"),"--project",str(project),"--output",str(p),
                    "--width",str(w),"--height",str(h),"--fps","30",*(["--preview-job"] if preview else [])],
                    check=True,timeout=120,stdout=sp.DEVNULL)
            wall=time.monotonic()-t
            return p,wall
        times=[[],[]]
        for i in range(rounds):
            artifacts={}
            for k in (range(2) if i%2==0 else reversed(range(2))):
                p,t=render(k,i,True);times[k].append(t)
                artifacts[k]=signatures(p)
            assert artifacts[0]==artifacts[1],name
        assert signatures(render(0,0,False)[0])==signatures(render(1,0,False)[0]),name
        print(name,"median seconds",[round(median(x),3) for x in times],
              "runs",[[round(y,3) for y in x] for x in times],"exact decoded video, timestamps and audio",flush=True)
