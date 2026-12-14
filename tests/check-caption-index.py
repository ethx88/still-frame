"""Compare emitted subtitle files over cut boundaries, retimes and unsorted cues."""
import importlib.util
from pathlib import Path
import random, sys, tempfile, time
from statistics import median
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Render"))
from motion import Cut
def art(name,root):
    spec=importlib.util.spec_from_file_location(name,root/"Render/art.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
old=art("baseline",Path(sys.argv[1]))
new=art("candidate",ROOT)
rng=random.Random(7357)

def cuts(n):
    out=[]
    for i in range(n):
        a=i*1.25
        out.append(Cut(a,a+rng.choice([.125,1,1.25]),rng.choice([.5,1,1.5,2]),
                       out[-1].stop if out else 0))
    return out
def captions(cs,n):
    out=[]
    for i in range(n):
        edge=rng.choice(cs)
        a=rng.choice([edge.start,edge.end,rng.uniform(0,cs[-1].end)])
        b=min(cs[-1].end,a+rng.choice([.005,.03,.3,1.8,5,15]))
        if b>a:
            out.append((a,b,f"Lời thoại {i} / đi tiếp\nDòng 2 {{ghi chú}} \\ dấu gạch"))
    rng.shuffle(out)
    return out
with tempfile.TemporaryDirectory(prefix="sf-captions-") as tmp:
    dst=[Path(tmp)/"a.ass",Path(tmp)/"b.ass"]
    for n,cue in [(1,0),(1,30),(8,90),(96,400),(512,3000),(1500,5000)]:
        cs=cuts(n);rows=captions(cs,cue)
        timings=[[],[]]
        for i in range(7):
            results=[None,None]
            for j in (range(2) if i%2==0 else reversed(range(2))):
                start=time.monotonic()
                results[j]=[old,new][j].captions(dst[j],rows,cs,1280,720)
                timings[j].append(time.monotonic()-start)
            assert results[0]==results[1] and dst[0].read_bytes()==dst[1].read_bytes(),n
        print(n,cue,[round(1000*median(x),3) for x in timings],"ms; exact subtitle bytes",flush=True)
