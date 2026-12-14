"""Byte parity and asset-generation timing for Stillframe's backdrop."""
from pathlib import Path
from statistics import median
import importlib.util, random, sys, tempfile, time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Render"))
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
old=load("old_art",Path(sys.argv[1])/"Render/art.py")
new=load("new_art",ROOT/"Render/art.py")
rng=random.Random(98)
with tempfile.TemporaryDirectory(prefix="sf-backdrop-") as tmp:
    left,right=[Path(tmp)/n for n in ["old.ppm","new.ppm"]]
    # Includes square and portrait output, no shadow or gradient, clipping,
    # odd geometry, rounded edges and resizing to at most 384 pixels.
    cases=[]
    for i in range(50):
        w,h=rng.choice([(2,2),(9,23),(371,404),(640,360),(3840,2160),(1080,1920),(1440,1440),(1920,832)])
        sw,sh=max(2,round(w*rng.uniform(.4,1))),max(2,round(h*rng.uniform(.4,1)))
        color='#'+bytes(rng.randrange(256) for _ in range(3)).hex()
        gradient='#'+bytes(rng.randrange(256) for _ in range(3)).hex() if i%3 else None
        cases.append((color,w,h,sw,sh,rng.choice([0,.5,12,72,280]),gradient,i%4!=0))
    for case in cases:
        old.backdrop(left,*case);new.backdrop(right,*case)
        assert left.read_bytes()==right.read_bytes(),case
    print("PASS: 50 pixel-exact assets",flush=True)
    for name,gradient,shadow in [("solid",None,False),("shadow",None,True),
                                  ("gradient","#6357A9",False),("gradient and shadow","#6357A9",True)]:
        case=("#19253D",1920,1080,1664,936,16,gradient,shadow)
        clocks=[[],[]]
        for j in range(7):
            for k in ([0,1] if j%2==0 else [1,0]):
                start=time.perf_counter()
                (old,new)[k].backdrop((left,right)[k],*case)
                clocks[k].append(time.perf_counter()-start)
            assert left.read_bytes()==right.read_bytes()
        print(name,"median ms",[round(1000*median(c),2) for c in clocks],flush=True)
