"""A single-frame time gap is not evidence that the visible match is the same object."""
import argparse
from fractions import Fraction as F
import importlib.util
import json
import os
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("mask_hd",ROOT/"tests/check-vfr-mask-hd.py")
hd=importlib.util.module_from_spec(spec)
spec.loader.exec_module(hd)


def scan_region(path, x, y, count):
    found=set(); black=set()
    args=["ffmpeg","-v","error","-threads","2","-i",str(path),"-an","-threads","1",
          "-f","rawvideo","-pix_fmt","rgb24","-"]
    with sp.Popen(args,stdout=sp.PIPE) as proc:
        for n in range(count):
            data=proc.stdout.read(hd.W*hd.H*3)
            assert len(data)==hd.W*hd.H*3,(path,n)
            a=np.frombuffer(data,np.uint8).reshape(hd.H,hd.W,3)
            patch=a[4*y+16:4*y+4*hd.motion.PH-12,4*x+12:4*x+68]
            if np.count_nonzero((patch[:,:,0]>170)&(patch[:,:,1]<75)&(patch[:,:,2]<75))>80:
                found.add(n)
            if max(a[80:-80:10,80:-80:10].mean(axis=(0,1)))<8:
                black.add(n)
        assert proc.stdout.read(1)==b"" and proc.wait(timeout=30)==0
    return found,black


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tracker",type=Path,required=True)
    ap.add_argument("--expect-prototype-leak",action="store_true",help="Reproduce the known failing experimental branch.")
    args=ap.parse_args()
    old=hd.motion.input_frame
    _,(x0,y0)=hd.motion.scene(19)
    def switched(n):
        a=old(n)
        if 21<=n<=24:
            # Genuine sensitive item stays where it was but changes layout.
            # The identical template at the expected new location is a decoy.
            a[y0:y0+hd.motion.PH,x0:x0+hd.motion.PW]=(228,228,228)
            a[y0+3:y0+30,x0+3:x0+15]=(11,9,249)
        return a
    hd.motion.input_frame=switched
    with TemporaryDirectory(prefix="stillframe-decoy-switch-") as folder:
        temp=Path(folder);src=temp/"screen.mp4";seed=temp/"seed.json";motion=temp/"motion.json"
        offset=F("0.35"); duration=offset+F("1.8")
        hd.encode(src,offset)
        timestamps=set(hd.vfr.timestamps(src))
        assert offset+F(19,60) in timestamps and offset+F(20,60) not in timestamps
        assert offset+F(21,60) in timestamps and offset+F(22,60) in timestamps
        _,(x,y)=hd.motion.scene(6)
        area={"start":float(offset),"end":float(duration),"anchor":float(offset+F(1,10)),
               "x":(4*x+2)/hd.W,"y":(4*y+1)/hd.H,
               "width":hd.motion.PW/hd.motion.W,"height":hd.motion.PH/hd.motion.H,
               "color":"#263655","kind":"solid"}
        seed.write_text(json.dumps(area))
        project={"screen":src.name,"duration":float(duration),
                 "segments":[{"start":float(offset),"end":float(duration),"rate":1}],
                 "style":{"padding":0,"cornerRadius":0,"shadow":False,"showCursor":False,"showClicks":False}}
        case=set(range(21,25))
        control=hd.render(temp,{**project,"masks":[]},"no-mask",60)
        red,black=scan_region(control,x0,y0,108)
        assert case<=red and not black, (red,black)
        rejects=[]
        for mode in ("baseline","clock"):
            env={**os.environ,"STILLFRAME_EXPERIMENTAL_DECODER_CLOCK":str(int(mode=="clock")),
                 "STILLFRAME_DIAGNOSTIC_MASK":"1"}
            result=sp.run([str(args.tracker.resolve()),"--source",str(src),"--mask",str(seed),"--output",str(motion)],
                          env=env,capture_output=True,text=True,check=True,timeout=180)
            accepted=[ln for ln in result.stderr.splitlines() if ln.startswith("single-gap continuation")]
            trace=json.loads(motion.read_text())
            out=hd.render(temp,{**project,"masks":[{**area,"tracking":trace}]},mode,60)
            assert hd.vfr.timestamps(out)==[F(i,60) for i in range(108)]
            red,black=scan_region(out,x0,y0,108)
            red=case & red
            black=case & black
            print(json.dumps({"variant":mode,"accepted":accepted,"markLeaks":sorted(red),
                   "blackDuringSwitch":sorted(black),"loss":trace["lost"]}),flush=True)
            if mode=="baseline":
                assert not red and black==case, (red,black)
            else:
                rejects=sorted(red)
        if args.expect_prototype_leak:
            assert rejects, "The negative-control experiment should be caught by the pixel check."
        else:
            assert not rejects,f"New track exposed the genuine marker on frames {rejects}."

if __name__=="__main__":
    main()
