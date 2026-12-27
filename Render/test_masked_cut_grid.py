"""Exact projected 60 Hz half-open cuts, including masked screen and camera."""
from fractions import Fraction
from bisect import bisect_right
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from render import Graph, edits, spans
from visuals import parse_masks
from test_render import CLI, binary, run, ffmpeg

STYLE = dict(aspect="source",padding=0,cornerRadius=0,shadow=False,showCursor=False,
             showClicks=False,showCamera=True,mirrorCamera=False,cameraAvoidClicks=False,
             cameraScale=.3,cameraPosition="bottom-right",cameraShape="square",cameraBorderWidth=0)
BASE = [(0,48),(96,144),(180,210)]
ODD = [(3,48),(96,147),(183,210)]

def segments(ranges):
    return [dict(start=a/60,end=b/60,rate=1) for a,b in ranges]

def solid(**extra):
    return dict(dict(start=0,end=3.5,kind="solid",color="#000000",strength=1,
                     x=.1,y=.56,width=.23,height=.17), **extra)

def lost():
    return solid(start=3.,end=3.5,tracking=dict(keyframes=[],lost=[dict(start=3.,end=3.5)]))

def moving():
    return solid(start=.05,end=3.5,tracking=dict(
        keyframes=[dict(t=t,x=x,y=.56) for t,x in
                   [(.05,.1),(.75,.12),(1.6,.1),(3.05,.12),(3.21,.1),(3.5,.12)]],
        lost=[dict(start=.8,end=1.6),dict(start=3.1,end=3.2)]))

def fixture(folder, name, size, irregular=False, delay=False):
    w,h=size
    raw=bytearray()
    for i in range(216):
        band=b"".join(bytes([220 if i&(1<<bit) else 23])*(hi-lo)
                      for bit in range(8)
                      for lo,hi in [(bit*w//8,(bit+1)*w//8)])
        # Camera stripe is in the center of the square badge; screen stripe
        # is disjoint from the moving box and visible camera.
        top,bottom=(h//2-16,h//2+16) if w==h else (10,44)
        raw.extend(bytes([65])*(w*top)+band*(bottom-top)+bytes([65])*(w*(h-bottom)))
        raw.extend(bytes([128])*(w*h//2))
    source=folder/name
    select=["-vf","select='not(eq(mod(n,11),4))'","-fps_mode","passthrough",
            "-enc_time_base","1/6000","-video_track_timescale","6000"] if irregular else []
    subprocess.run([binary("ffmpeg"),"-nostdin","-v","error","-f","rawvideo",
                    "-pix_fmt","yuv420p","-s",f"{w}x{h}","-r","60","-i","-",
                    *select,"-c:v","libx264","-preset","ultrafast","-threads","1",
                    "-bf","0",source],input=bytes(raw),check=True,timeout=30)
    if delay:
        shifted=folder/("late-"+name)
        run(binary("ffmpeg"),"-nostdin","-v","error","-itsoffset","0.3","-i",source,
            "-map","0:v:0","-c:v","copy","-copyts",shifted)
        return shifted
    return source

def physical(path,w,h,x,width,y):
    meta=json.loads(run(binary("ffprobe"),"-v","error","-select_streams","v:0",
        "-show_frames","-show_streams","-show_entries","stream=time_base:frame=best_effort_timestamp",
        "-of","json",path))
    pts=[Fraction(meta["streams"][0]["time_base"])*f["best_effort_timestamp"] for f in meta["frames"]]
    pixels=ffmpeg("-i",path,"-an","-pix_fmt","rgb24","-fps_mode","passthrough",
                  "-threads","1","-f","rawvideo","-")
    stride=w*h*3
    assert len(pixels)==len(pts)*stride
    labels=[sum(1<<k for k in range(8)
                if pixels[n*stride+(y*w+int(x+(k+.5)*width/8))*3]>125)
            for n in range(len(pts))]
    return labels,pts,pixels

def projection(path,size,camera):
    w,h=size
    labels,pts,_=physical(path,w,h,0,w,90 if camera else 26)
    ticks=[int(t*60+Fraction(1,2)) for t in pts]
    return labels,pts,ticks,[labels[max(0,bisect_right(ticks,i)-1)] for i in range(216)]

def check_case(test,folder,screen,cam,intervals,masks,preview):
    p=folder/"project.json";out=folder/"output.mp4"
    p.write_text(json.dumps(dict(screen=screen.name,camera=cam.name,duration=3.6,
                                 segments=segments(intervals),style=STYLE,masks=masks)))
    run(sys.executable,"-B",CLI,"--project",p,"--output",out,"--width",320,"--height",180,
        "--fps",60,*(["--preview-job","--quality","draft"] if preview else []))
    screen_ids,pts,rgb=physical(out,320,180,0,320,26)
    cam_ids,cam_pts,_=physical(out,320,180,260,54,147)
    labels,raw_pts,_,src=projection(screen,(320,180),False)
    cam_labels,raw_cam_pts,cam_ticks,face=projection(cam,(180,180),True)
    test.assertEqual(len(set(labels)),len(labels))
    test.assertEqual(len(set(cam_labels)),len(cam_labels))
    selected=[i for a,b in intervals for i in range(a,b)]
    want=[src[i] for i in selected]
    black=[]
    for j,i in enumerate(selected):
        if any(Fraction(str(g["start"]))<=Fraction(i,60)<Fraction(str(g["end"]))
               for m in masks for g in (m.get("tracking",{}).get("lost",[]) +
               ([m] if m["kind"]=="solid" and not m.get("tracking") and
                 (m["x"],m["y"],m["width"],m["height"])==(0,0,1,1) else []))):
            black.append(j)
            want[j]=0
    test.assertEqual(pts,[Fraction(j,60) for j in range(len(selected))])
    test.assertEqual(cam_pts,pts)
    test.assertEqual(screen_ids,want)
    test.assertEqual([cam_ids[j] for j,i in enumerate(selected) if i>=cam_ticks[0]],
                     [face[i] for i in selected if i>=cam_ticks[0]])
    stride=320*180*3
    for j in black:
        # Sensitive source marker strip exactly opaque, not camera pixels.
        test.assertEqual(max(rgb[j*stride:j*stride+44*320*3]),0)
        for y in range(180):
            test.assertEqual(max(rgb[j*stride+y*320*3:j*stride+(y*320+25)*3]),0)
    if cam_ticks[0]>0:
        absent=[j for j,i in enumerate(selected) if i<cam_ticks[0]]
        test.assertTrue(absent)
        for j in absent:
            row=rgb[j*stride+(147*320+262)*3:j*stride+(147*320+310)*3]
            test.assertLess(max(row),100)
    return raw_pts,raw_cam_pts

class MaskedCutGrid(unittest.TestCase):
    def test_branches_only_on_exact_aligned_masked_60_hz_multi_cut(self):
        def graph(cuts=segments(BASE),fps=60,seek=0,masks=[lost()],label="screen"):
            g=Graph(Path("."),fps,edits(dict(segments=cuts),3.6)[0])
            g.masks=parse_masks(spans(masks,3.6))
            g.seek_seconds=seek
            g.video("0",label,{"width":320,"height":180},STYLE)
            return "\n".join(g.lines)
        for label in ("screen","cam"):
            with self.subTest(label=label):
                v=graph(label=label)
                self.assertIn("lt(pts,800000)",v)
                self.assertIn("lt(pts,1600000)",v)
                self.assertIn("lt(PTS,1600000)",v)
                if label=="screen":
                    self.assertIn("[protectedSource]settb=AVTB,setpts=",v)
                    self.assertIn("drawbox=x=0:y=0:w=iw:h=ih:",v)
                for opts in (dict(fps=30),dict(fps=24),dict(seek=.1),
                             dict(cuts=[dict(start=0,end=.8,rate=2),*segments(BASE)[1:]]),
                             dict(cuts=[dict(start=0,end=.800001,rate=1),*segments(BASE)[1:]]),
                             dict(cuts=[segments(BASE)[0],dict(start=1.600001,end=2.4,rate=1),segments(BASE)[2]]),
                             dict(cuts=segments([(0,49),(97,144),(180,210)])),
                             dict(cuts=[dict(start=.8,end=1.6,rate=1)])):
                    s=graph(label=label,**opts)
                    self.assertNotIn("lt(PTS,",s)
                    self.assertNotIn("[protectedSource]settb=AVTB,setpts=",s)
    def test_exact_cfr_gap_keeps_screen_camera_and_lost_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);screen=fixture(folder,"screen.mov",(320,180));cam=fixture(folder,"camera.mov",(180,180))
            for preview in (True,False):
                with self.subTest(preview=preview):
                    check_case(self,folder,screen,cam,BASE,[lost()],preview)
            check_case(self,folder,screen,cam,ODD,[moving()],True)
            # Critical safety control: the newly admitted In (source96)
            # is exactly the onset of an entire-screen cover, or a lost
            # Sensitive track. The source stripe/left band must be black
            # from the seam while the independent camera shows source96.
            whole=solid(start=1.6,end=2.4,x=0,y=0,width=1,height=1)
            lost_onset=solid(start=1.6,end=2.4,
                tracking=dict(keyframes=[],lost=[dict(start=1.6,end=2.4)]))
            for m in (whole,lost_onset):
                with self.subTest(onset="lost" if m.get("tracking") else "solid"):
                    check_case(self,folder,screen,cam,BASE,[m],True)
                    check_case(self,folder,screen,cam,BASE,[m],False)
    def test_irregular_physical_pts_and_delayed_camera_still_use_projected_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            screen=fixture(folder,"screen.mov",(320,180),irregular=True)
            cam=fixture(folder,"camera.mov",(180,180),irregular=True,delay=True)
            pts,cpts=check_case(self,folder,screen,cam,BASE,[solid()],False)
            self.assertGreater(len(set(b-a for a,b in zip(pts,pts[1:]))),1)
            self.assertEqual(cpts[0],Fraction(3,10))
            self.assertGreater(len(set(b-a for a,b in zip(cpts,cpts[1:]))),1)

if __name__=="__main__":
    unittest.main()
