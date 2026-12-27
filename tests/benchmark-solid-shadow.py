"""Reproducible paired local static PPM benchmark. Run without competing workload.
No whole-app/playback/capture speed or memory claim.
"""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import gc,hashlib,importlib.util,json,resource,statistics,subprocess,sys,time,tracemalloc
ROOT=Path(__file__).resolve().parents[1]
PROTOCOL=Path(__file__).with_name("solid-shadow-protocol.json")
def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else b.read_bytes()).hexdigest()
def load(root,name):
    sys.path.insert(0,str(root/"Render"))
    spec=importlib.util.spec_from_file_location(name,root/"Render/art.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    sys.path.pop(0);return m
def args(row):
    name,w,h,sw,sh,r,bg,gradient,shadow,batch=row
    return (bg,w,h,sw,sh,r,gradient,shadow),batch
def call(m,p,row,timed=True):
    a,batch=args(row)
    cpu=time.process_time_ns();wall=time.perf_counter_ns()
    for _ in range(batch):m.backdrop(p,*a)
    return {"cpu":time.process_time_ns()-cpu,"wall":time.perf_counter_ns()-wall,"sha256":sha(p)}
def memory(m,p,row):
    a,batch=args(row);gc.collect();tracemalloc.start()
    start=tracemalloc.get_traced_memory()[0]
    m.backdrop(p,*a)
    peak=tracemalloc.get_traced_memory()[1]-start;tracemalloc.stop()
    return peak
def median(values):return statistics.median(values)
def metrics(pairs):
    ratios=[q[1]["cpu"]/q[0]["cpu"] for q in pairs]
    wall=[q[1]["wall"]/q[0]["wall"] for q in pairs]
    savings=[(q[0]["cpu"]-q[1]["cpu"])/1e6 for q in pairs]
    return {"medianCpuRatio":median(ratios),"ratioRange":[min(ratios),max(ratios)],"pairsLower":sum(x<1 for x in ratios),
            "medianCpuSavingsMs":median(savings),"medianCpuMs":[median([q[i]["cpu"]/1e6 for q in pairs]) for i in (0,1)],
            "medianWallRatio":median(wall),"wallRatioRange":[min(wall),max(wall)]}
def run(baseline,out):
    protocol=json.loads(PROTOCOL.read_text());assert (baseline/"Render/motion.py").read_bytes()==(ROOT/"Render/motion.py").read_bytes()
    old,new=load(baseline,"old_solid_art"),load(ROOT,"new_solid_art")
    result={"protocolSHA256":sha(PROTOCOL),"oldArt":sha(baseline/"Render/art.py"),"newArt":sha(ROOT/"Render/art.py"),"cases":[],"memory":[]}
    with TemporaryDirectory(prefix="sf-solid-shadow-bench-") as d:
        paths=[Path(d)/n for n in ("a.ppm","b.ppm")]
        for group in ("selected","controls"):
            for row in protocol[group]:
                name=row[0]
                warm=[call(old,paths[0],row),call(new,paths[1],row)]
                assert warm[0]["sha256"]==warm[1]["sha256"],name
                expected=warm[0]["sha256"];pairs=[];aa=[];orders=[]
                for n in range(16):
                    order=[0,1] if n%2==0 else [1,0];pairs.append([None,None]);orders.append("AB" if n%2==0 else "BA")
                    for k in order:pairs[-1][k]=call((old,new)[k],paths[k],row)
                    assert all(x["sha256"]==expected for x in pairs[-1]),name
                for n in range(8):
                    order=[0,1] if n%2==0 else [1,0];aa.append([None,None])
                    for k in order:aa[-1][k]=call(old,paths[k],row)
                    assert all(x["sha256"]==expected for x in aa[-1]),name
                m=metrics(pairs);a=metrics(aa);aa_count=sum(.67<=q[1]["cpu"]/q[0]["cpu"]<=1.5 for q in aa)
                ok_aa=.8<=a["medianCpuRatio"]<=1.25 and aa_count>=6
                ok=(m["medianCpuRatio"]<=.75 and m["pairsLower"]>=14 and m["medianCpuSavingsMs"]>=5) if group=="selected" else m["medianCpuRatio"]<=1.10
                item={"group":group,"name":name,"input":row,"warm":warm,"orders":orders,"AB":pairs,"AA":aa,
                      "metrics":m,"AAmetrics":a,"AAinRange":aa_count,"gate":ok and ok_aa,"byteSHA256":expected}
                result["cases"].append(item);out.write_text(json.dumps(result,indent=2))
                print(group,name,"CPU",m,"AA median",a["medianCpuRatio"],"AA within",aa_count,"gate",ok and ok_aa,flush=True)
        # Separate trace scope. Fresh-process RSS includes interpreter/import;
        # no timing comparisons here and no whole-app memory inference.
        for row in (protocol["selected"][0],protocol["selected"][2],protocol["selected"][4]):
            traces=[memory(m,p,row) for m,p in zip((old,new),paths)]
            rss=[]
            for n in range(6):
                order=[0,1] if n%2==0 else [1,0];values=[None,None]
                for k in order:
                    root=(baseline,ROOT)[k]
                    cmd=[sys.executable,"-B",__file__,"--worker-root",str(root),"--worker-row",json.dumps(row),"--worker-path",str(paths[k])]
                    values[k]=int(subprocess.check_output(cmd,text=True).strip())
                rss.append(values)
            result["memory"].append({"name":row[0],"tracePeakDeltaBytes":traces,"freshProcessMaxRSSKiB":rss,
                "rssMedianKiB":[median([p[i] for p in rss]) for i in (0,1)]})
            print("MEMORY",result["memory"][-1],flush=True)
    result["passed"]=all(x["gate"] for x in result["cases"]);out.write_text(json.dumps(result,indent=2))
    print("PASS" if result["passed"] else "HOLD",flush=True)
    return 0 if result["passed"] else 1
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--worker-root",type=Path);p.add_argument("--worker-row");p.add_argument("--worker-path",type=Path)
    a=p.parse_args()
    if a.worker_root:
        row=json.loads(a.worker_row);m=load(a.worker_root,"solid_memory");m.backdrop(a.worker_path,*args(row)[0])
        print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    else:
        assert a.baseline and a.output and not a.output.exists()
        raise SystemExit(run(a.baseline.resolve(),a.output))
