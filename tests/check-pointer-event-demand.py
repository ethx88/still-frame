"""Compare synthetic previews and manual exports with and without pointer metadata."""
import argparse, hashlib, json, statistics, subprocess as sp, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--baseline",type=Path,required=True)
p.add_argument("--rounds",type=int,default=3)
p.add_argument("--full-length",action="store_true",help="Include a 20 minute generated source; check the plain path only.")
args=p.parse_args()
roots=[args.baseline.resolve(),ROOT]
W,H=160,90
def cmd(*parts):
    return sp.check_output(parts,stderr=sp.PIPE,timeout=100)
def media(*parts):
    return cmd("ffmpeg","-nostdin","-loglevel","error","-y",*parts)
def result(path):
    video=media("-i",path,"-map","0:v:0","-f","framemd5","-")
    audio=media("-i",path,"-map","0:a:0","-f","s32le","-")
    return [hashlib.sha256(x).hexdigest() for x in (video,audio)]
with tempfile.TemporaryDirectory(prefix="sf-pointer-demand-") as d:
    work=Path(d)
    seconds=1200 if args.full_length else 4
    media("-f","lavfi","-i",f"color=c=blue:s=160x90:r=30:d={seconds}","-f","lavfi","-i",
          f"sine=frequency=997:duration={seconds}","-c:v","libx264","-threads","2","-preset","ultrafast","-c:a","aac",work/"screen.mov")
    media("-f","lavfi","-i","color=c=lime:s=80x46:r=30:d=4","-c:v","libx264","-threads","1",work/"camera.mov")
    payload=[{"t":i/60,"x":(i%53)/53,"y":(i%57)/57,"kind":"move"} for i in range(72000)]
    payload.extend([{"t":0.30,"x":0.91,"y":0.85,"kind":"click"},{"t":0.52,"x":0.91,"y":0.85,"kind":"click"}])
    log=work/"events.json"
    log.write_text(json.dumps({"events":payload}))
    project=work/"project.json"
    base={"screen":"screen.mov","events":"events.json","duration":seconds,
          "segments":[{"start":.2,"end":1.7,"rate":1}],"sourceSize":{"width":W,"height":H},
          "style":{"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
                   "showCursor":False,"showClicks":False,"cameraShape":"square"}}
    # The first 4 s are a real generated recording; later metadata entries
    # simulate an extensive log so the cost of reading unused entries is measurable.
    cases=[("plain",{},{}),("fixed_camera",{"camera":"camera.mov"},{}),
           ("hidden_camera",{"camera":"camera.mov"},{"showCamera":False,"cameraAvoidClicks":True}),
           ("avoid_only",{"camera":"camera.mov"},{"cameraAvoidClicks":True}),
           ("cursor_only",{},{"showCursor":True}),("click_only",{},{"showClicks":True})]
    def render(root,label,draft):
        out=work/(label+".mp4")
        start=time.monotonic()
        cmd(sys.executable,str(root/"Render/render.py"),"--project",str(project),"--output",str(out),
            "--width","160","--height","90","--fps","30",*(["--preview-job"] if draft else []))
        return out,time.monotonic()-start
    details={}
    for label,add,style in (cases[:1] if args.full_length else cases):
        data={**base,**add,"style":{**base["style"],**style}}
        project.write_text(json.dumps(data))
        report=[[],[]]
        trial_runs=args.rounds if label=="plain" else 1
        comparable={}
        for i in range(trial_runs):
            for k in (range(2) if i%2==0 else reversed(range(2))):
                out,elapsed=render(roots[k],f"{label}-{i}-{k}",True)
                report[k].append(elapsed)
                comparable[k]=result(out)
            assert comparable[0]==comparable[1],(label,comparable)
        for k in range(2):
            out,_=render(roots[k],f"{label}-export-{k}",False)
            comparable[k]=result(out)
        assert comparable[0]==comparable[1],(label,comparable)
        details[label]=comparable[0]
        print(label,"seconds",[[round(x,3) for x in r] for r in report],
              "medians",[round(statistics.median(r),3) for r in report],
              "identical decoded frames, timestamps and sound",flush=True)
    if args.full_length:
        sys.exit()
    assert details["fixed_camera"]!=details["avoid_only"]
    assert details["plain"]!=details["cursor_only"] and details["plain"]!=details["click_only"]
    assert details["hidden_camera"]==details["plain"]
    # Missing pointer data must still fail when a feature depends on it.
    # Malformed optional logs are not read on the disabled route.
    log.write_text("{malformed")
    project.write_text(json.dumps(base))
    out,_=render(ROOT,"unused-malformed-log",True)
    assert result(out)[0]
    project.write_text(json.dumps({**base,"style":{**base["style"],"showCursor":True}}))
    try: render(ROOT,"required-malformed-log",True)
    except sp.CalledProcessError as e:
        assert b"property name" in e.stderr or b"JSON" in e.stderr,e.stderr
    else: raise AssertionError("A required log was ignored.")
