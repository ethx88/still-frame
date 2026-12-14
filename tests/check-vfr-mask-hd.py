"""Synthetic real-size dropped-frame tracking with nonzero source start."""
import argparse
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("vfr", ROOT/"tests/check-vfr-mask-edits.py")
vfr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vfr)
motion = vfr.motion
W,H = 4*motion.W,4*motion.H


def encode(path, offset):
    args=["ffmpeg","-v","error","-filter_threads","2","-f","rawvideo","-pix_fmt","bgr24",
          "-s",f"{W}x{H}","-r","60","-i","-","-vf","select='not(eq(mod(n+2,11),0))'",
          "-fps_mode","vfr","-output_ts_offset",f"{float(offset):.6f}",
          "-c:v","libx264","-preset","veryfast","-threads","4","-crf","22","-pix_fmt","yuv420p",str(path)]
    with sp.Popen(args,stdin=sp.PIPE) as p:
        for n in range(motion.FRAMES):
            a=motion.input_frame(n)
            if 92<=n<97:
                a[22:22+motion.PH,32:32+motion.PW]=(43,27,24)
                _,(x,y)=motion.scene(n)
                a[y-38:y-38+motion.PH,x:x+motion.PW]=motion.PATCH
            a=a.repeat(4,axis=0).repeat(4,axis=1)
            # Fractional phase on the 640x360 matching grid.
            a[1:,2:]=a[:-1,:-2].copy()
            a[0,:]=a[:,:2]=(43,27,24)
            p.stdin.write(a.tobytes())
        p.stdin.close()
        assert p.wait(timeout=120)==0


def render(work, config, label, fps):
    project,out=work/f"{label}.json",work/f"{label}.mp4"
    project.write_text(json.dumps(config))
    sp.run([sys.executable,"-B",str(ROOT/"Render/render.py"),"--project",str(project),
            "--output",str(out),"--width",str(W),"--height",str(H),"--fps",str(fps)],
           check=True,timeout=150)
    return out


def inspect(path, count):
    red=set(); black=set()
    command=["ffmpeg","-v","error","-threads","2","-i",str(path),"-an","-threads","1","-f","rawvideo","-pix_fmt","rgb24","-"]
    with sp.Popen(command,stdout=sp.PIPE) as p:
        for n in range(count):
            data=p.stdout.read(W*H*3)
            assert len(data)==W*H*3,(path,n,len(data))
            a=np.frombuffer(data,np.uint8).reshape(H,W,3)
            if max(a[80:-80:10,80:-80:10].mean(axis=(0,1)))<8:
                black.add(n)
            if ((a[:,:,0]>175)&(a[:,:,1]<75)&(a[:,:,2]<75)).any():
                red.add(n)
        assert p.stdout.read(1)==b"" and p.wait(timeout=30)==0
    return red,black


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracker",type=Path,required=True)
    parser.add_argument("--offset",type=Fraction,default=Fraction("0.35"))
    args=parser.parse_args()
    off=args.offset
    with TemporaryDirectory(prefix="stillframe-vfr-hd-") as folder:
        work=Path(folder)
        movie=work/"screen.mp4"
        encode(movie,off)
        pts=vfr.timestamps(movie)
        assert pts[0]==off and pts[-1]==off+Fraction(107,60), (off,pts[0],pts[-1])
        assert len(pts)==99 and set(b-a for a,b in zip(pts,pts[1:]))=={Fraction(1,60),Fraction(2,60)}
        duration=off+Fraction(9,5)
        _,(x,y)=motion.scene(6)
        mask={"kind":"solid","color":"#263655","start":float(off),"end":float(duration),
              "anchor":float(off+Fraction(1,10)),"x":(4*x+2)/W,"y":(4*y+1)/H,
              "width":motion.PW/motion.W,"height":motion.PH/motion.H}
        seed,res=work/"seed.json",work/"track.json"
        seed.write_text(json.dumps(mask))
        sp.run([str(args.tracker.resolve()),"--source",str(movie),"--mask",str(seed),"--output",str(res)],
               check=True,timeout=180)
        trace=json.loads(res.read_text())
        out_of_bounds=work/"out-of-bounds.json"
        out_of_bounds.write_text(json.dumps({**mask,"end":float(duration)+0.2}))
        invalid=work/"invalid-track.json"
        failed=sp.run([str(args.tracker.resolve()),"--source",str(movie),"--mask",str(out_of_bounds),
                       "--output",str(invalid)],capture_output=True,text=True,timeout=30)
        assert failed.returncode and "extends beyond the source" in failed.stderr and not invalid.exists()

        assert trace["keyframes"] and trace["lost"],trace
        expected=[float(off+Fraction(n,60)) for n in (80,94)]
        print(json.dumps({"sourceStart":str(off),"sourceDecodedFrames":len(pts),
                          "expectedLost":expected,"lost":trace["lost"]}),flush=True)
        assert all(any(g["start"]<=t<g["end"] for g in trace["lost"]) for t in expected)
        assert not any(g["start"]<=float(off+Fraction(89,60))<g["end"] for g in trace["lost"])
        cases=[
            [("0.113","1.279","1.25"),("1.303","1.453",".75"),("1.482","1.706","2"),("1.717","1.8","1")],
            [("0.05",".433","2.5"),("1.253","1.325","1.5"),("1.39","1.533",".5"),("1.553","1.8","1.5")],
        ]
        for j,cuts in enumerate(cases):
            exact=[(off+Fraction(a),off+Fraction(b),Fraction(r)) for a,b,r in cuts]
            cuts=[(float(a),float(b),float(r)) for a,b,r in exact]
            project={"screen":movie.name,"duration":float(duration),
                     "segments":[{"start":a,"end":b,"rate":r} for a,b,r in cuts],
                     "style":{"padding":0,"cornerRadius":0,"shadow":False,"showCursor":False,"showClicks":False}}
            for fps in (30,60):
                total=round(sum((b-a)/r for a,b,r in exact)*fps)
                out=render(work,{**project,"masks":[{**mask,"tracking":trace}]},f"solid-{j}-{fps}",fps)
                red,black=inspect(out,total)
                required=vfr.required_blackout(cuts,trace,fps,total)
                assert vfr.timestamps(out)==[Fraction(i,fps) for i in range(total)]
                control=render(work,{**project,"masks":[]},f"control-{j}-{fps}",fps)
                seen,none=inspect(control,total)
                print(json.dumps({"case":j,"fps":fps,"frames":total,"black":sorted(black),
                     "requiredBlack":sorted(required),"controlRedFrames":len(seen),"leak":sorted(red)}),flush=True)
                assert len(seen)>total//3 and not none, (j,fps)
                assert not red,(j,fps,"visible sensitive marker",sorted(red))
                assert required <= black,(j,fps,"missing blackout",sorted(required-black))
                assert len(black)<total//2,(j,fps,"too much blackout",sorted(black))

if __name__=="__main__":
    main()
