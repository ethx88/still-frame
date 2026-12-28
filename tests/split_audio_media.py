"""Synthetic split continuity proof helpers; deliberately independent of Render/."""
import hashlib
import json
import math
import os
import shutil
import subprocess as sp
import sys
from array import array
from fractions import Fraction as F
from pathlib import Path

W, H, FRAME = 160, 90, 21600
ROOT = Path(__file__).resolve().parents[1]

def binary(name):
    explicit = os.environ.get("STILLFRAME_" + name.upper())
    if explicit:
        return str(Path(shutil.which(explicit) or explicit).resolve())
    for prefix in ("/opt/homebrew", "/usr/local"):
        p = Path(prefix) / "opt" / "ffmpeg-full" / "bin" / name
        if p.is_file():
            return str(p)
    return shutil.which(name) or name

FF, FP = binary("ffmpeg"), binary("ffprobe")

def capture(*args, data=None, cwd=None, env=None):
    cmd = list(map(str, args))
    p = sp.run(cmd, input=data, stdout=sp.PIPE, stderr=sp.PIPE,
               cwd=cwd, env=env, timeout=120)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} failed ({p.returncode}): {p.stderr[-2000:].decode(errors='replace')}")
    return p.stdout

def ff(*args, data=None, cwd=None, env=None):
    return capture(FF, "-nostdin", "-loglevel", "error", "-y", *args,
                   data=data, cwd=cwd, env=env)

def probe(path):
    return json.loads(capture(FP, "-v", "error", "-show_streams", "-show_packets",
                              "-show_data_hash", "sha256", "-of", "json", path))

def stream(probed, kind):
    return next(x for x in probed["streams"] if x["codec_type"] == kind)

def packets(probed, kind):
    return [x for x in probed["packets"] if x["codec_type"] == kind]

def timing(probed, kind):
    s = stream(probed, kind)
    tb = F(s["time_base"])
    def tick(v):
        return None if v is None else int(v) * tb
    # Packet order matters, including DTS and the encoder's initial delay.
    return (tick(s.get("start_pts")), tick(s.get("duration_ts")),
            tuple(tuple(tick(p.get(k)) for k in ("pts", "dts", "duration"))
                  for p in packets(probed, kind)),
            tuple(json.dumps(p.get("side_data_list",[]),sort_keys=True)
                  for p in packets(probed,kind)))

def clocks(probed):
    return tuple(timing(probed, k) for k in ("video", "audio"))

def presentation_timing(video_clock):
    """Only for intentionally different picture content in the wrong-cut negative.

    Preserve start/end/count and per-picture presentation duration. A different
    coded picture can legitimately change packet ordering; every positive
    comparison still checks the complete ordered clocks with side data.
    """
    start,duration,rows,_=video_clock
    return (start,start+duration,len(rows),tuple(sorted((pts,dur) for pts,_,dur in rows)))

def actual_video(path, marked):
    raw = ff("-threads", "1", "-i", path, "-map", "0:v:0",
             "-pix_fmt", "yuv420p", "-f", "rawvideo", "-")
    digest = ff("-threads", "1", "-i", path, "-map", "0:v:0", "-f", "framemd5", "-")
    assert len(raw) % FRAME == 0
    lines = [s.split(",") for s in digest.decode().splitlines() if s and not s.startswith("#")]
    assert len(lines) == len(raw)//FRAME and "#tb 0: 1/30" in digest.decode()
    for i, line in enumerate(lines):
        assert tuple(map(int, line[:5])) == (0, i, i, 1, FRAME)
        assert hashlib.md5(raw[i*FRAME:(i+1)*FRAME]).hexdigest() == line[5].strip()
    return raw, digest, picture_ids(raw) if marked else None

def audio(path, raw=False):
    return ff("-threads", "1", "-i", path, "-map", "0:a:0",
              "-ar", "48000", "-f", "f32le" if raw else "s16le", "-")

def picture_ids(raw):
    result = []
    for off in range(0, len(raw), FRAME):
        y = raw[off:off+W*H]
        ident = 0
        for bit in range(8):
            x = 8+bit*18
            a = sum(sum(y[row*W+x+3:row*W+x+13]) for row in range(9, 19))/100
            b = sum(sum(y[row*W+x+3:row*W+x+13]) for row in range(31, 41))/100
            if not (min(a,b) <= 80 and max(a,b) >= 176 and abs(a-b) >= 100):
                return None
            ident |= int(a>b) << bit
        result.append(ident)
    return result

def fixtures(parent):
    orig, marked = parent/"original", parent/"marked"
    orig.mkdir(); marked.mkdir()
    gate = "between(t,0.69,0.84)+between(t,1.43,1.58)+between(t,2.18,2.33)+between(t,3.2,3.38)"
    micgate = "between(t,0.41,0.58)+between(t,1.18,1.34)+between(t,1.9,2.09)+between(t,2.9,3.25)"
    ff("-f","lavfi","-i","testsrc2=s=160x90:r=60:d=4",
       "-f","lavfi","-i",f"aevalsrc='0.24*sin(2*PI*997*t)*({gate})':s=48000:d=4",
       "-c:v","libx264","-threads","2","-c:a","pcm_s16le",orig/"screen.mov")
    ff("-f","lavfi","-itsoffset","0.25","-i",
       f"aevalsrc='0.17*sin(2*PI*(1703*t+700*t*t))*({micgate})':s=48000:d=3.75",
       "-c:a","pcm_s16le",orig/"mic.mov")
    shutil.copyfile(orig/"mic.mov",marked/"mic.mov")
    src = bytearray(ff("-threads","1","-i",orig/"screen.mov","-map","0:v:0",
                       "-pix_fmt","yuv420p","-f","rawvideo","-"))
    assert len(src) == 240*FRAME
    for i in range(240):
        k=i*FRAME
        for bit in range(8):
            x=8+bit*18
            bright=224 if (i>>bit)&1 else 32
            for row in range(6,22):
                src[k+row*W+x:k+row*W+x+16] = bytes([bright])*16
            for row in range(28,44):
                src[k+row*W+x:k+row*W+x+16] = bytes([256-bright])*16
        for off in (14400,18000):
            src[k+off+3*80:k+off+22*80] = bytes([128])*(19*80)
    (marked/"source.yuv").write_bytes(src)
    ff("-f","rawvideo","-pixel_format","yuv420p","-video_size","160x90","-framerate","60",
       "-i",marked/"source.yuv","-i",orig/"screen.mov","-map","0:v:0","-map","1:a:0",
       "-c:v","libx264","-qp","0","-threads","2","-c:a","copy",marked/"screen.mov")
    actual=ff("-threads","1","-i",marked/"screen.mov","-map","0:v:0",
              "-pix_fmt","yuv420p","-f","rawvideo","-")
    assert actual==src and picture_ids(actual)==list(range(240))
    p=probe(marked/"screen.mov"); tb=F(stream(p,"video")["time_base"])
    assert sorted(int(x["pts"])*tb for x in packets(p,"video"))==[F(i,60) for i in range(240)]
    assert audio(orig/"screen.mov")==audio(marked/"screen.mov")
    return orig,marked

def nearest(x):
    return math.floor(x+F(1,2))

def expected(segments):
    """Fixed CFR60 synthetic fixture and its existing 30 Hz legacy projection.

    This is a timing oracle, not an ideal-cadence assertion or general renderer.
    In particular, the 2x AVTB rounding has existing +1 source tick cases.
    """
    runs=[]; total=F(0)
    for a,b,r in segments:
        a,b,r=map(lambda x:F(str(x)),(a,b,r)); end=total+(b-a)/r
        if runs and runs[-1][1]==a and runs[-1][2]==r:
            runs[-1]=(runs[-1][0],b,r,runs[-1][3])
        else:
            runs.append((a,b,r,total))
        total=end
    n=round(total*30)
    samples=min(round(total*48000),n*1600)
    if len(runs)==1 and runs[0][0]==0 and runs[0][2]==1:
        ids=[2*i for i in range(n)]
    else:
        candidates=[]
        # Independent rational source PTS; old AVTB projected integer ticks,
        # half-open source admission, truncating setpts, then nearest output
        # tick and latest admitted picture. These fixtures have aligned In.
        for j in range(math.ceil(runs[-1][1]*60)):
            pts=nearest(F(j*1000000,60)); t=pts*1e-6
            for a,b,r,off in runs:
                if nearest(a*1000000)<=pts<nearest(b*1000000):
                    p=int((float(off)+max(0.0,t-float(a))/float(r))/1e-6)
                    candidates.append((nearest(F(p*30,1000000)),j));break
        ids=[];i=0;last=candidates[0][1]
        for k in range(n):
            while i<len(candidates) and candidates[i][0]<=k:
                last=candidates[i][1];i+=1
            ids.append(last)
    # Existing measured MP4 mux rounding for these exact fixtures (48kHz).
    # Raw sample count and matched A/V packet clocks remain exact.
    declared={179200:179184,89600:89568,143997:144000}.get(samples,samples)
    return n,samples,declared,ids

def quality(raw, encoded):
    """The fixed, calibrated synthetic test bounds; not a perceptual metric."""
    if len(raw)!=len(encoded) or len(raw)%FRAME:
        return False
    # Per-frame PSNR >=36dB (whole planar buffer and luma), mean <=2.5,
    # max code delta <=64, each plane's 16x16 block mean <=10.
    max_mse=65025/10**3.6
    for off in range(0,len(raw),FRAME):
        d=bytes(abs(a-b) for a,b in zip(raw[off:off+FRAME],encoded[off:off+FRAME]))
        if max(d)>64 or sum(d)>2.5*FRAME or sum(x*x for x in d)>max_mse*FRAME:
            return False
        if sum(x*x for x in d[:14400])>max_mse*14400:
            return False
        for start,w,h in ((0,160,90),(14400,80,45),(18000,80,45)):
            for y in range(0,h,16):
                hh=min(16,h-y)
                for x in range(0,w,16):
                    ww=min(16,w-x)
                    if sum(sum(d[start+r*w+x:start+r*w+x+ww]) for r in range(y,y+hh))>10*ww*hh:
                        return False
    return True

def exact_raw(a,b):
    return a==b

def exact_ids(ids,expected_ids):
    return ids is not None and ids==expected_ids

def wrapper(parent):
    p=parent/"capture-ffmpeg"
    p.write_text("""#!/usr/bin/env python3
import json, os, pathlib, shutil, sys
a=sys.argv[1:]
if '-/filter_complex' in a:
 d=pathlib.Path(os.environ['SF_TEST_CAPTURE'])
 assert not (d/'graph.txt').exists()
 shutil.copy2(a[a.index('-/filter_complex')+1],d/'graph.txt')
 (d/'argv.json').write_text(json.dumps(a))
os.execv(os.environ['SF_TEST_FFMPEG'],[os.environ['SF_TEST_FFMPEG'],*a])
""")
    p.chmod(0o700)
    return p

def verify_clock(p,n,samples,declared,raw):
    v,a=stream(p,"video"),stream(p,"audio")
    assert (v["width"],v["height"],a["channels"],int(a["sample_rate"]))==(160,90,2,48000)
    assert v["codec_name"]==("rawvideo" if raw else "h264")
    assert a["codec_name"]==("pcm_f32le" if raw else "aac")
    vc,ac=clocks(p); assert sorted(t[0] for t in vc[2])==[F(i,30) for i in range(n)]
    assert all(t[2]==F(1,30) for t in vc[2])
    assert ac[0]==0
    if raw:
        # NUT can omit stream duration metadata; packet duration is exact.
        assert ac[2][0][0]==0
        assert all(x[0]==x[1] and x[2]>0 for x in ac[2])
        assert all(x[0]+x[2]==y[0] for x,y in zip(ac[2],ac[2][1:]))
        assert ac[2][-1][0]+ac[2][-1][2]==F(samples,48000)
    else:
        assert vc[0]==0 and vc[1]==F(n,30) and ac[1]==F(declared,48000)
        assert ac[2][0][0]==F(-1024,48000)
        assert all(x[0]==x[1] and x[2]>0 for x in ac[2])
        assert all(x[0]+x[2]==y[0] for x,y in zip(ac[2],ac[2][1:]))
        assert ac[2][-1][0]+ac[2][-1][2]==F(declared,48000)
        skip=next(x for x in packets(p,"audio")[0]["side_data_list"]
                  if x["side_data_type"]=="Skip Samples")
        assert skip["skip_samples"]==1024 and skip["discard_padding"]==0
    return vc,ac

def fixture_pin(fixture):
    return tuple(hashlib.sha256((fixture/n).read_bytes()).hexdigest()
                 for n in ("screen.mov","mic.mov"))

def render_case(parent,fixture,cap,root,label,segments,preview,style=None,expectation=None,*,pins):
    assert fixture_pin(fixture)==pins
    d=parent/label;d.mkdir()
    project=fixture/"project.json"
    model={"duration":4,"screen":"screen.mov","mic":"mic.mov",
           "style":{"aspect":"source","padding":0,"shadow":False,"cornerRadius":0,
                    "showClicks":False,"showCursor":False,**(style or {})},
           "segments":[{"start":a,"end":b,"rate":r} for a,b,r in segments]}
    project.write_text(json.dumps(model))
    out=d/"actual.mp4"
    capture(sys.executable,"-B",root/"Render/render.py","--project",project,
            "--output",out,"--width",160,"--height",90,"--fps",30,
            *(["--preview-job"] if preview else []),
            env={**os.environ,"STILLFRAME_FFMPEG":str(cap),
                 "SF_TEST_FFMPEG":FF,"SF_TEST_CAPTURE":str(d)})
    assert fixture_pin(fixture)==pins
    g=(d/"graph.txt").read_text(); args=json.loads((d/"argv.json").read_text())
    assert g.count("[out]")==g.count("[audio]")==1
    (d/"probe-graph.txt").write_text(g+";\n[out]split=2[enc][rawv];\n[audio]asplit=2[enca][rawa]")
    args[-1]=str(d/"instrumented.mp4")
    args[args.index("graph.txt")]="probe-graph.txt"
    args[args.index("[out]")]="[enc]"; args[args.index("[audio]")]="[enca]"
    dur=args[args.index("-t")+1]
    args+=["-map","[rawv]","-map","[rawa]","-c:v","rawvideo","-threads","1",
           "-pix_fmt","yuv420p","-c:a","pcm_f32le","-r","30","-fps_mode","cfr",
           "-map_metadata","-1","-t",dur,"-f","nut",str(d/"raw.nut")]
    capture(FF,*args,cwd=d)
    assert fixture_pin(fixture)==pins
    marked=fixture.name=="marked"
    n,samples,declared,ids=expectation or expected(segments)
    rp,ap,ip=probe(d/"raw.nut"),probe(out),probe(d/"instrumented.mp4")
    # Preserve the actual operands and probe metadata if any hard check fails.
    for name,metadata in (("raw",rp),("actual",ap),("instrumented",ip)):
        (d/(name+".probe.json")).write_text(json.dumps(metadata,indent=2)+"\n")
    raw,_,ri=actual_video(d/"raw.nut",marked)
    av,md5,ai=actual_video(out,marked)
    iv,_,ii=actual_video(d/"instrumented.mp4",marked)
    rc=verify_clock(rp,n,samples,declared,True)
    ac=verify_clock(ap,n,samples,declared,False)
    ic=verify_clock(ip,n,samples,declared,False)
    ra,aa,ia=audio(d/"raw.nut",True),audio(out),audio(d/"instrumented.mp4")
    assert len(raw)==len(av)==len(iv)==n*FRAME
    assert len(ra)==samples*8 and aa==ia and ac==ic
    assert len(aa)==len(ia)==4*math.ceil(F(declared,1024))*1024
    assert quality(raw,av) and (av==iv or quality(raw,iv)), label+" lossy quality"
    assert fixture_pin(fixture)==pins
    return {"label":label,"out":out,"raw":raw,"ra":ra,"pcm":aa,
            "rc":rc,"ac":ac,"ic":ic,"md5":md5,"ids":(ri,ai,ii),
            "expected":(n,samples,declared,ids),"probe":ap}

def assert_marker(row):
    assert all(exact_ids(x,row["expected"][3]) for x in row["ids"]), row["label"]+" physical IDs"

def same_pair(a,b,marked):
    legacy=a["md5"]==b["md5"]
    # Keep the original lossy assertion visible, but it measures the encoder
    # as well as the edit graph; --legacy-exact-lossy runs the intact old gate.
    print(f'{a["label"]} / {b["label"]}: legacy decoded framemd5 '+("MATCH" if legacy else "DIFFER"),flush=True)
    assert exact_raw(a["raw"],b["raw"]), "pre-encoder picture bytes differ"
    assert exact_raw(a["ra"],b["ra"]), "pre-encoder float PCM differs"
    assert a["pcm"]==b["pcm"], "decoded AAC PCM differs"
    assert a["rc"]==b["rc"] and a["ac"]==a["ic"]==b["ac"]==b["ic"], "A/V clock differs"
    assert a["expected"]==b["expected"]
    if marked:
        assert_marker(a);assert_marker(b)

def little_array(code, data):
    a=array(code);a.frombytes(data)
    if sys.byteorder!="little":
        a.byteswap()
    return a

def little_bytes(a):
    if sys.byteorder!="little":
        a=array(a.typecode,a);a.byteswap()
    return a.tobytes()

def independent_constant_audio(fixture, rate):
    """Physical signed sample slices and separate atempo, not Render's graph."""
    screen,mic=fixture/"screen.mov",fixture/"mic.mov"
    pa,pb=probe(screen),probe(mic)
    for p,start in ((pa,0),(pb,12000)):
        s=stream(p,"audio")
        assert s["channels"]==1 and int(s["sample_rate"])==48000
        assert int(s["start_pts"])*F(s["time_base"])==F(start,48000)
    a=little_array("h",audio(screen));b=little_array("h",audio(mic))
    assert len(a)==192000 and len(b)==180000
    coefficient=array("f",[math.sqrt(.5)])[0]
    sa=array("f",(x/32768*coefficient for x in a[:180000]))
    sb=array("f",[0])*12000+array("f",(x/32768*coefficient for x in b[:168000]))
    n=round(F(180000)/F(str(rate)))
    def convert(x):
        stereo=array("f",(v for word in x for v in (word,word)))
        if rate==1:
            return stereo
        data=ff("-f","f32le","-ar",48000,"-ac",2,"-i","-",
                "-af",f"atempo={rate},apad=whole_len={n},atrim=end_sample={n}",
                "-f","f32le","-",data=little_bytes(stereo))
        return little_array("f",data)
    left,right=convert(sa),convert(sb)
    mixed=array("f",(x+y for x,y in zip(left,right)))
    assert len(left)==len(right)==len(mixed)==2*n and max(map(abs,mixed))<.97
    return little_bytes(mixed),little_bytes(left)

def matrix(parent,fixture,cap,baseline,pins):
    marked=fixture.name=="marked"
    ref=None
    for rate in (.5,1,1.5,2):
        whole=[(0,3.75,rate)]
        independent,_=independent_constant_audio(fixture,rate)
        split=[(i*.75,(i+1)*.75,rate) for i in range(5)]
        for preview in (True,False):
            p=f"{rate}-{int(preview)}"
            a=render_case(parent,fixture,cap,baseline,p+"-whole",whole,preview,pins=pins)
            b=render_case(parent,fixture,cap,baseline,p+"-old-split",split,preview,pins=pins)
            c=render_case(parent,fixture,cap,ROOT,p+"-candidate-split",split,preview,pins=pins)
            same_pair(a,b,marked);same_pair(a,c,marked)
            assert all(x["ra"]==independent[:len(x["ra"])] for x in (a,b,c)), "physical signed source/slice/tempo PCM differs"
            if marked and rate==1 and preview:
                ref=c
    for label,seg in [("gap",[(0,.75,.5),(1.0,1.75,.5),(2,3,.5)]),
                      ("rate-change",[(0,.75,.5),(.75,1.5,1.5),(1.5,2.5,.5)]),
                      ("small-gap",[(0,.74997,.5),(.75,1.5,.5)])]:
        a=render_case(parent,fixture,cap,baseline,label+"-old",seg,True,pins=pins)
        b=render_case(parent,fixture,cap,ROOT,label+"-candidate",seg,True,pins=pins)
        same_pair(a,b,marked)
    normal=[(0,.75,.5),(.75,1.5,1.5),(1.75,3.25,.5)]
    refined=[(0,.375,.5),(.375,.75,.5),(.75,1.125,1.5),(1.125,1.5,1.5),
             (1.75,2.5,.5),(2.5,3.25,.5)]
    for preview in (True,False):
        p="normalized-"+str(int(preview));s={"micNoiseReduction":True,"normalizeAudio":True}
        a=render_case(parent,fixture,cap,baseline,p+"-old",normal,preview,s,pins=pins)
        b=render_case(parent,fixture,cap,ROOT,p+"-candidate",refined,preview,s,pins=pins)
        same_pair(a,b,marked)
    return ref

def negatives(parent,fixture,cap,ref,pins):
    # Actual renderer changes preserve length but must fail the intended
    # source/picture or PCM predicate; never weaken a positive expectation.
    e=ref["expected"]
    wrong=render_case(parent,fixture,cap,ROOT,"wrong-cut",[(0,1,1),(1+1/30,3.75+1/30,1)],True,expectation=e,pins=pins)
    ref_clock,wrong_clock=ref["ac"][0],wrong["ac"][0]
    ref_pts,wrong_pts=presentation_timing(ref_clock),presentation_timing(wrong_clock)
    (parent/"wrong-cut-contrast.json").write_text(json.dumps({
        "reference_ordered_clock":ref_clock,"wrong_ordered_clock":wrong_clock,
        "reference_presentation":ref_pts,"wrong_presentation":wrong_pts,
        "reference_ids":ref["ids"],"wrong_ids":wrong["ids"],
        "reference_raw_sha256":hashlib.sha256(ref["raw"]).hexdigest(),
        "wrong_raw_sha256":hashlib.sha256(wrong["raw"]).hexdigest(),
    },indent=2,default=str)+"\n")
    assert wrong_pts==ref_pts, "wrong-cut changed presentation time/count"
    assert not exact_raw(wrong["raw"],ref["raw"]) and not exact_ids(wrong["ids"][1],e[3])
    mute=render_case(parent,fixture,cap,ROOT,"wrong-mic",[(0,3.75,1)],True,{"micVolume":0},pins=pins)
    assert exact_raw(mute["raw"],ref["raw"]) and not exact_raw(mute["ra"],ref["ra"]) and mute["pcm"]!=ref["pcm"]
    _,source_only=independent_constant_audio(fixture,1)
    assert mute["ra"]==source_only[:len(mute["ra"])]
    print("negative actual wrong cut and mic: rejected",flush=True)
    for tag in ("wrong-source-slot","one-raw-word","local-quality"):
        z=bytearray(ref["raw"]); k=30*FRAME
        if tag=="wrong-source-slot":
            z[k:k+FRAME]=z[k+FRAME:k+2*FRAME]
        elif tag=="one-raw-word":
            z[k+13000]^=1
        else:
            for y in range(60,76):
                for x in range(32,48):
                    pos=k+y*W+x;z[pos]=0 if z[pos]>127 else 255
        out=parent/(tag+".mp4")
        ff("-f","rawvideo","-pixel_format","yuv420p","-video_size","160x90","-framerate","30",
           "-i","-","-an","-c:v","libx264","-preset","veryfast","-crf","17",
           "-pix_fmt","yuv420p","-movflags","+faststart","-threads","4","-r","30",
           "-fps_mode","cfr","-map_metadata","-1","-t","3.733333333",out,data=bytes(z))
        encoded,_,ids=actual_video(out,True)
        assert len(encoded)==len(ref["raw"]) and not exact_raw(bytes(z),ref["raw"])
        if tag=="wrong-source-slot":
            assert not exact_ids(ids,e[3]) and ids[30]==62
        elif tag=="one-raw-word":
            assert sum(a!=b for a,b in zip(z,ref["raw"]))==1 and exact_ids(ids,e[3]) and quality(ref["raw"],encoded)
        else:
            assert exact_ids(ids,e[3]) and not quality(ref["raw"],encoded)
        print("negative actual encoded "+tag+": rejected",flush=True)
    z=bytearray(ref["ra"]);z[48000*8]^=1
    assert not exact_raw(bytes(z),ref["ra"])
    print("negative one float word: rejected",flush=True)
    for kind in ("video","audio"):
        out=parent/("timestamp-"+kind+".mp4")
        opts=["-map","1:v:0","-map","0:a:0"] if kind=="video" else ["-map","0:v:0","-map","1:a:0"]
        ff("-i",ref["out"],"-itsoffset","0.033333","-i",ref["out"],*opts,
           "-c","copy","-map_metadata","-1",out)
        q=probe(out);p=ref["probe"]
        for track in ("video","audio"):
            assert [x["data_hash"] for x in packets(q,track)]==[x["data_hash"] for x in packets(p,track)]
        other="audio" if kind=="video" else "video"
        assert timing(q,other)==timing(p,other)
        assert timing(q,kind)!=timing(p,kind) and clocks(q)!=clocks(p)
        print("negative timestamp-only "+kind+": rejected",flush=True)

def run(parent,baseline):
    orig,marked=fixtures(parent)
    cap=wrapper(parent)
    orig_work=parent/"original-runs";orig_work.mkdir()
    mark_work=parent/"marked-runs";mark_work.mkdir()
    op,mp=fixture_pin(orig),fixture_pin(marked)
    matrix(orig_work,orig,cap,baseline,op)
    ref=matrix(mark_work,marked,cap,baseline,mp)
    neg=parent/"negatives";neg.mkdir()
    negatives(neg,marked,cap,ref,mp)
    assert fixture_pin(orig)==op and fixture_pin(marked)==mp
    print("split continuity: exact raw A/V, actual output clocks/PCM, physical IDs and bounded lossy fidelity; 21 pairs per fixture, eight negatives",flush=True)

