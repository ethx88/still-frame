"""Observe whether metadata-only split changes decoded frames on NTSC source timing."""
from pathlib import Path
from itertools import zip_longest
import json,subprocess as sp,sys,tempfile
root=Path(__file__).resolve().parents[1]
diagnose="--diagnose" in sys.argv[1:]
if len(sys.argv)>1 and not sys.argv[1].startswith("--"): root=Path(sys.argv[1])
def call(*args):
    return sp.check_output(list(map(str,args)),stderr=sp.PIPE,timeout=120)
def ff(*args):
    return call("ffmpeg","-nostdin","-loglevel","error","-y",*args)
with tempfile.TemporaryDirectory(prefix="sf-fractional-split-video-") as t:
    t=Path(t)
    ff("-f","lavfi","-i","testsrc2=s=160x90:r=60000/1001:d=4",
       "-c:v","libx264","-threads","2","-pix_fmt","yuv420p",t/"screen.mov")
    p=t/"project.json"
    endpoints=[.0375,.555375,1.29965,2.22872,3.0998,3.87265]
    for fps in (24,30,60):
        for r in (.5,1,1.5):
            out={}
            for key,bounds in [("whole",[endpoints[0],endpoints[-1]]),("split",endpoints)]:
                data={"screen":"screen.mov","duration":4,"segments":[{"start":a,"end":b,"rate":r}
                    for a,b in zip(bounds,bounds[1:])],
                    "style":{"aspect":"source","padding":0,"shadow":False,"cornerRadius":0,"showCursor":False,"showClicks":False}}
                p.write_text(json.dumps(data))
                dest=t/f"{fps}-{r}-{key}.mp4"
                call(sys.executable,"-B",root/"Render/render.py","--project",p,"--output",dest,
                     "--width",160,"--height",90,"--fps",fps)
                out[key]=ff("-i",dest,"-map","0:v:0","-fps_mode","passthrough","-f","framemd5","-").splitlines()
            observed=[i for i,(a,b) in enumerate(zip_longest(out["whole"],out["split"])) if a!=b]
            print(fps,r,"whole/split line counts",[len(out[k]) for k in ("whole","split")],
               "unequal lines",len(observed),"first indices",observed[:8],flush=True)
            if not diagnose: assert not observed,(fps,r,len(observed))
    if not diagnose and len(sys.argv)>2:
        stable=Path(sys.argv[2])
        ff("-f","lavfi","-itsoffset","0.125","-i","smptebars=s=80x46:r=30:d=4",
           "-c:v","libx264","-threads","1","-pix_fmt","yuv420p",t/"camera.mov")
        def render(engine,label,segments,masks,preview):
            data={"screen":"screen.mov","camera":"camera.mov","duration":4,
                  "segments":[{"start":a,"end":b,"rate":r} for a,b,r in segments],
                  "masks":masks,"style":{"aspect":"source","padding":0,"shadow":False,
                     "cornerRadius":0,"showCursor":False,"showClicks":False,"cameraShape":"square"}}
            p.write_text(json.dumps(data))
            dest=t/(label+".mp4")
            call(sys.executable,"-B",engine/"Render/render.py","--project",p,"--output",dest,
                 "--width",160,"--height",90,"--fps",60,*(["--preview-job"] if preview else []))
            return ff("-i",dest,"-map","0:v:0","-fps_mode","passthrough","-f","framemd5","-")
        masked=[{"start":.4,"end":2.7,"kind":"solid","x":.1,"y":.2,"width":.2,"height":.2,"color":"#171717"}]
        for preview in (True,False):
            for label,seg,mask in [("true-gap",[(.0375,.555375,.5),(.555405,1.29965,.5)],[]),
                    ("new-rate",[(.0375,.555375,.5),(.555375,1.29965,1.5)],[]),
                    ("any-mask",[(.0375,.555375,.5),(.555375,1.29965,.5), (1.29965,2.22872,.5)],masked)]:
                ref=render(stable,label+"-ref",seg,mask,preview)
                got=render(root,label+"-got",seg,mask,preview)
                assert ref==got,(label,preview)
                print(label,"picture and timestamps unchanged with delayed camera",preview,flush=True)
            original=[(.0375,1.29965,.5),(1.29965,2.22872,1.5),(2.4,3.87,1)]
            transparent=[(.0375,.555375,.5),(.555375,1.29965,.5),
                         (1.29965,1.955555,1.5),(1.955555,2.22872,1.5),(2.4,3.87,1)]
            ref=render(root,"mixed-ref",original,[],preview)
            got=render(root,"mixed-got",transparent,[],preview)
            assert ref==got,preview
            print("mixed gap and rate with transparent sub-splits: exact picture including delayed camera",preview,flush=True)
