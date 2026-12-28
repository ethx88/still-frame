"""Unchanged-speed splits should not restart audio stretching or add dropouts."""
from array import array
from pathlib import Path
import argparse, hashlib, json, subprocess as sp, sys, tempfile, time
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--baseline",type=Path,default=ROOT)
p.add_argument("--diagnose",action="store_true",help="Measure unpatched behavior.")
args=p.parse_args()
def capture(*cmd):
    return sp.check_output(list(map(str,cmd)),stderr=sp.PIPE,timeout=120)
def ff(*cmd):
    return capture("ffmpeg","-nostdin","-loglevel","error","-y",*cmd)
def pcm(f):
    data=array('h',ff("-i",f,"-map","0:a:0","-ar","48000","-f","s16le","-"))
    return data
def frames(f):
    return hashlib.sha256(ff("-i",f,"-map","0:v:0","-f","framemd5","-")).hexdigest()
def mr_diff(a,b):
    assert len(a)==len(b),(len(a),len(b))
    changed=sum(x!=y for x,y in zip(a,b))
    maxdiff=max(abs(x-y) for x,y in zip(a,b))
    return changed,maxdiff
with tempfile.TemporaryDirectory(prefix="sf-split-audio-") as t:
    d=Path(t)
    # Pulses straddle arbitrary edit seams. The mic starts a quarter second
    # late and uses a distinct waveform from system audio.
    gate="between(t,0.69,0.84)+between(t,1.43,1.58)+between(t,2.18,2.33)+between(t,3.2,3.38)"
    micgate="between(t,0.41,0.58)+between(t,1.18,1.34)+between(t,1.9,2.09)+between(t,2.9,3.25)"
    ff("-f","lavfi","-i","testsrc2=s=160x90:r=60:d=4",
       "-f","lavfi","-i",f"aevalsrc='0.24*sin(2*PI*997*t)*({gate})':s=48000:d=4",
       "-c:v","libx264","-threads","2","-c:a","pcm_s16le",d/"screen.mov")
    ff("-f","lavfi","-itsoffset","0.25","-i",
       f"aevalsrc='0.17*sin(2*PI*(1703*t+700*t*t))*({micgate})':s=48000:d=3.75",
       "-c:a","pcm_s16le",d/"mic.mov")
    path=d/"project.json"
    base={"duration":4,"screen":"screen.mov","mic":"mic.mov",
          "style":{"aspect":"source","padding":0,"shadow":False,"cornerRadius":0,"showClicks":False,"showCursor":False}}
    def render(root,case,segments,preview):
        path.write_text(json.dumps({**base,"segments":[{"start":a,"end":b,"rate":r} for a,b,r in segments]}))
        out=d/(case+".mp4")
        t=time.monotonic()
        capture(sys.executable,"-B",root/"Render/render.py","--project",path,"--output",out,
                "--width","160","--height","90","--fps","30",*(["--preview-job"] if preview else []))
        return out,round(time.monotonic()-t,3)
    for rate in (.5,1,1.5,2):
        whole=[(0,3.75,rate)]
        split=[(i*.75,(i+1)*.75,rate) for i in range(5)]
        for preview in (True,False):
            x,t1=render(args.baseline, f"whole-{rate}-{preview}",whole,preview)
            y,t2=render(args.baseline, f"old-split-{rate}-{preview}",split,preview)
            z,t3=render(ROOT, f"new-split-{rate}-{preview}",split,preview)
            a,b,c=map(pcm,(x,y,z))
            print(rate,"preview" if preview else "export","baseline differing samples / peak",
                  mr_diff(a,b),"candidate",mr_diff(a,c),"seconds",[t1,t2,t3],flush=True)
            if not args.diagnose:
                assert frames(x)==frames(z), "an unmasked transparent split changed the unsplit video"
            if not args.diagnose: assert a==c, f"{rate}× split inserted a non-transparent audio seam"
    for label,real_edits in [
        ("gap",[(0,.75,.5),(1.0,1.75,.5),(2,3,.5)]),
        ("rate-change",[(0,.75,.5),(.75,1.5,1.5),(1.5,2.5,.5)]),
        ("small-gap",[(0,.74997,.5),(.75,1.5,.5)]),
    ]:
        a,_=render(args.baseline,label+"-baseline",real_edits,True)
        b,_=render(ROOT,label+"-candidate",real_edits,True)
        assert pcm(a)==pcm(b) and frames(a)==frames(b),label
        print(label,"PCM and decoded video identical to baseline",flush=True)
    if not args.diagnose:
        normal=[(0,.75,.5),(.75,1.5,1.5),(1.75,3.25,.5)]
        refined=[(0,.375,.5),(.375,.75,.5),(.75,1.125,1.5),(1.125,1.5,1.5),
                 (1.75,2.50,.5),(2.50,3.25,.5)]
        base["style"].update({"micNoiseReduction":True,"normalizeAudio":True})
        for preview in (True,False):
            reference,_=render(args.baseline,f"normalized-original-{preview}",normal,preview)
            edited,_=render(ROOT,f"normalized-splits-{preview}",refined,preview)
            assert pcm(reference)==pcm(edited)
            print("mixed speed and gap with transparent splits, noise reduction and normalization: PCM exact",preview,flush=True)
