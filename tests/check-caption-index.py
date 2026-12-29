"""Compare current ASS bytes and independently verify dense frame-clock membership."""
import argparse
import hashlib
import inspect
import importlib.util
import json
from fractions import Fraction as F
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile

CASES = ((1,0),(1,30),(8,90),(96,400),(512,3000),(1500,5000))
RATES = (15,30,60)

def load(root, name):
    spec = importlib.util.spec_from_file_location(name, root/"Render/art.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def fixtures(Cut):
    # Preserve the historical seed, draw order, six sizes and unsorted rows.
    rng = random.Random(7357)
    for n, cue in CASES:
        cs = []
        for i in range(n):
            a = i*1.25
            cs.append(Cut(a, a+rng.choice([.125,1,1.25]), rng.choice([.5,1,1.5,2]),
                          cs[-1].stop if cs else 0))
        rows = []
        for i in range(cue):
            c = rng.choice(cs)
            a = rng.choice([c.start,c.end,rng.uniform(0,cs[-1].end)])
            b = min(cs[-1].end,a+rng.choice([.005,.03,.3,1.8,5,15]))
            if b>a:
                rows.append((a,b,f"Lời thoại {i} / đi tiếp\nDòng 2 {{ghi chú}} \\ dấu gạch"))
        rng.shuffle(rows)
        yield n,cue,cs,rows

def expected_text(raw):
    # Independent literal contract for the neutral historical generated text.
    prefix, suffix = raw.split("\n")
    assert suffix == "Dòng 2 {ghi chú} \\ dấu gạch"
    return prefix + r"\N" + "Dòng 2 ｛ghi chú｝ ＼ dấu gạch"

def rational(value):
    return F(str(value))

def timeline(cs,rows,fps,frames):
    """Inverse each actual output tick independently; no renderer lookup math."""
    spans, offset = [], F(0)
    for c in cs:
        a,b,r = map(rational,(c.start,c.end,c.rate))
        stop = offset+(b-a)/r
        spans.append((a,r,offset,stop))
        offset = stop
    starts = sorted((rational(a),i) for i,(a,b,s) in enumerate(rows))
    ends = sorted((rational(b),i) for i,(a,b,s) in enumerate(rows))
    active, cuts, begin, end = set(),0,0,0
    # Independent source-time sweep, using strict half-open end removal.
    # Gather expected ranges per original cue row and original cut.
    members, fragments = [], {}
    for tick in range(frames):
        t = F(tick,fps)
        while cuts<len(spans) and t>=spans[cuts][3]:
            cuts+=1
        if cuts==len(spans):
            members.append(())
            continue
        a,r,o,_ = spans[cuts]
        source = a+(t-o)*r
        while begin<len(starts) and starts[begin][0]<=source:
            active.add(starts[begin][1]); begin+=1
        while end<len(ends) and ends[end][0]<=source:
            active.discard(ends[end][1]); end+=1
        members.append(tuple(sorted(active)))
        for i in active:
            key = (i,cuts)
            if key in fragments:
                assert fragments[key][1]==tick, ("noncontiguous oracle fragment",key,tick)
                fragments[key][1]=tick+1
            else:
                fragments[key]=[tick,tick+1]
    records=[(i,*interval) for (i,cut),interval in sorted(fragments.items())]
    return members,records

def timecode(s):
    assert re.fullmatch(r"(?:0|[1-9][0-9]*):[0-5][0-9]:[0-5][0-9]\.[0-9]{2}",s), ("noncanonical timecode",s)
    h,m,ss=s.split(":")
    return int(h)*3600+int(m)*60+F(ss)

def check_ass(data, result, rows, fps, frames, expected):
    members, records = expected
    text_to_row={expected_text(raw):i for i,(_,_,raw) in enumerate(rows)}
    assert len(text_to_row)==len(rows)
    lines=data.decode("utf-8").splitlines()
    idx=lines.index("[Events]")
    assert lines[idx+1]=="Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    events=[]
    for line in lines[idx+2:]:
        fields=line.split(",",9)
        assert len(fields)==10 and fields[0]=="Dialogue: 0" and fields[3:9]==["Default","","0","0","0",""], ("unexpected record",line)
        a,b=timecode(fields[1]),timecode(fields[2])
        assert 0<=a<b
        assert fields[9] in text_to_row, ("wrong text/escaping",fields[9])
        events.append((a,b,text_to_row[fields[9]]))
    assert result is bool(events), ("return value",result,len(events))
    starts=sorted((a,i) for i,(a,b,row) in enumerate(events))
    ends=sorted((b,i) for i,(a,b,row) in enumerate(events))
    active=set(); s=e=0; observed={}
    for tick in range(frames):
        t=F(tick,fps)
        while s<len(starts) and starts[s][0]<=t:
            active.add(starts[s][1]);s+=1
        while e<len(ends) and ends[e][0]<=t:
            active.discard(ends[e][1]);e+=1
        # Dialogue row order is actual file order, not re-sorted cue order.
        actual=tuple(events[i][2] for i in sorted(active))
        assert actual==members[tick], ("frame membership/order",fps,tick,actual,members[tick])
        for i in active:
            if i in observed:
                assert observed[i][1]==tick
                observed[i][1]=tick+1
            else:
                observed[i]=[tick,tick+1]
    assert len(observed)==len(events), ("frame-empty/outside fragment",len(events),len(observed))
    for i,(a,b,_) in enumerate(events):
        first,last=observed[i]
        # Values must straddle the sampled edge strictly, not sit on a
        # positive CFR tick. Tick zero already has time zero.
        assert (a==0 if first==0 else F(first-1,fps)<a<F(first,fps)), ("start edge",a,first)
        assert F(last-1,fps)<b<F(last,fps), ("end edge",b,last)
    actual=[(row,*observed[i]) for i,(_,_,row) in enumerate(events)]
    assert actual==records, ("fragment order/range",len(actual),len(records))
    return len(events)

def digest(x):
    return hashlib.sha256(x).hexdigest()

def stamp(t):
    # Only used for deliberate negative injection at exact 15fps sample-safe times.
    return f"0:00:{t//100:02d}.{t%100:02d}"

def negatives(module,Cut,work):
    # Deliberate independent control: two overlapping rows, two cuts with gap.
    cs=[Cut(0,1,1,0),Cut(2,3,1,1)]
    rows=[(.2,2.8,"Lời thoại 0 / đi tiếp\nDòng 2 {ghi chú} \\ dấu gạch"),(.4,.8,"Lời thoại 1 / đi tiếp\nDòng 2 {ghi chú} \\ dấu gạch")]
    fps,frames=15,30
    ex=timeline(cs,rows,fps,frames)
    path=work/"negative-control.ass"
    result=module.captions(path,rows,cs,1280,720,fps,frames)
    data=path.read_bytes()
    assert check_ass(data,result,rows,fps,frames,ex)==3
    lines=data.decode("utf-8").splitlines()
    ii=[i for i,l in enumerate(lines) if l.startswith("Dialogue:")]
    assert len(ii)==3
    # Actual first fragment [0.2,1) overlaps original row1 [0.4,0.8);
    # shifting onset from observed first to 0.26 s excludes tick 3 (0.2).
    shifted=lines.copy(); fields=shifted[ii[0]].split(",",9); fields[1]=stamp(26);shifted[ii[0]]=",".join(fields)
    missing=[l for i,l in enumerate(lines) if i!=ii[0]]
    duplicated=lines.copy();duplicated.insert(ii[0],lines[ii[0]])
    reordered=lines.copy();reordered[ii[0]],reordered[ii[2]]=reordered[ii[2]],reordered[ii[0]]
    unescaped=lines.copy();unescaped[ii[0]]=unescaped[ii[0]].replace("｛ghi chú｝ ＼","{ghi chú} \\")
    # Joining two adjacent edited fragments of row0 preserves every
    # sampled active set but loses the original source-cut fragment.
    merged=lines.copy()
    f0,f1=[merged[i].split(",",9) for i in ii[:2]]
    assert f0[2]==f1[1] and f0[9]==f1[9]
    f0[2]=f1[2]
    merged[ii[0]]=",".join(f0)
    del merged[ii[1]]
    failures={}
    for label,ll in (("shift",shifted),("missing",missing),("duplicate",duplicated),
                     ("order",reordered),("escape",unescaped),("merged",merged)):
        faulty=("\n".join(ll)+"\n").encode()
        assert faulty!=data
        (work/f"negative-{label}.ass").write_bytes(faulty)
        try:
            check_ass(faulty,True,rows,fps,frames,ex)
        except AssertionError as failure:
            msg=str(failure)
            reason={"escape":"wrong text/escaping","merged":"fragment order/range"}.get(label,"frame membership/order")
            assert reason in msg, (label,msg)
            failures[label]={"sha":digest(faulty),"reject":msg}
        else:
            raise AssertionError(("negative escaped detection",label))
    return failures

def main(a,b,work):
    sys.path.insert(0,str(b/"Render"))
    from motion import Cut
    mods=[load(a,"baseline"),load(b,"candidate")]
    work.mkdir(exist_ok=True,parents=True)
    ledger=[]
    for n,cue,cs,rows in fixtures(Cut):
        for fps in RATES:
            frames=max(1,round(cs[-1].stop*fps))
            ex=timeline(cs,rows,fps,frames)
            outputs=[None,None]; results=[None,None]
            for j in ((0,1) if len(ledger)%2==0 else (1,0)):
                dst=work/f"{n}-{cue}-{fps}-{j}.ass"
                results[j]=mods[j].captions(dst,rows,cs,1280,720,fps,frames)
                outputs[j]=dst.read_bytes()
                assert check_ass(outputs[j],results[j],rows,fps,frames,ex)==len(ex[1])
            assert outputs[0]==outputs[1] and results[0]==results[1],(n,cue,fps)
            row=dict(cuts=n,requestedCues=cue,actualCues=len(rows),fps=fps,frames=frames,
                fragments=len(ex[1]),activeMemberships=sum(map(len,ex[0])),sha=digest(outputs[0]),bytes=len(outputs[0]),
                expectedSHA=digest(json.dumps(ex,ensure_ascii=False,separators=(",",":")).encode()))
            ledger.append(row)
            print(json.dumps(row,ensure_ascii=False),flush=True)
    negative=negatives(mods[1],Cut,work)
    print(json.dumps(negative,ensure_ascii=False),flush=True)
    (work/"proof.json").write_text(json.dumps({"cases":ledger,"negatives":negative},ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path,help="Source checkout with current seven-argument frame-clock caption API (0.5.97 or later).")
    opts=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    baseline=opts.baseline.resolve()
    sys.path.insert(0,str(root/"Render"))
    try:
        inspect.signature(load(baseline,"api_check").captions).bind(None,[],[],1280,720,30,1)
    except (OSError,AttributeError,TypeError,ImportError) as exc:
        parser.error(f"Baseline must support seven-argument frame-clock captions: {exc}")
    work=Path(tempfile.mkdtemp(prefix="sf-caption-index-"))
    try:
        main(baseline,root,work)
    except BaseException:
        print(f"Synthetic caption evidence retained at {work}",file=sys.stderr)
        raise
    else:
        shutil.rmtree(work)
