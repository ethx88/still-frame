"""Actual captioned projected 60 Hz picture selection on the admitted plain canvas."""
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import render
from test_render import binary, CLI, ffmpeg, run

W,H,N = 320,180,96
STYLE = dict(aspect="source", padding=0, cornerRadius=0, borderWidth=0,
             shadow=False, showCursor=False, showClicks=False, effect="none")
DECIMAL = [(0,.1,1),(.2,.9,2),(1,1.1,1)]
STRICT = [(0,.25,1),(.5,1,2),(1.25,1.5,1)]
ROWS = [(.025,.075,"I"),(.08,.31,"JOIN QA"),(.31,.55,"MMMMMMMM"),
        (.92,.94,"GAP"),(1.02,1.09,"TAIL"),(1.091,1.092,"EMPTY")]

def fixture(path, irregular):
    raw=bytearray()
    for n in range(N):
        y=bytearray([65])*(W*H)
        for k in range(9):
            lo,hi=k*W//9,(k+1)*W//9
            for row in range(10,44):
                y[row*W+lo:row*W+hi]=bytes([220 if n&(1<<k) else 23])*(hi-lo)
        raw.extend(y)
        raw.extend(bytes([128])*(W*H//2))
    extra=(["-vf","settb=1/6000,setpts='N*100+if(eq(mod(N,6),1),61,if(eq(mod(N,6),4),-55,0))'",
            "-fps_mode","passthrough","-enc_time_base","1/6000","-video_track_timescale","6000",
            "-bsf:v","setts=duration=100"] if irregular else [])
    subprocess.run([binary("ffmpeg"),"-nostdin","-v","error","-f","rawvideo",
                    "-pix_fmt","yuv420p","-s",f"{W}x{H}","-framerate","60","-i","-",
                    *extra,"-threads","1","-c:v","libx264","-bf","0","-pix_fmt","yuv420p",path],
                   input=raw,check=True,timeout=30)

def decode(path):
    doc=json.loads(run(binary("ffprobe"),"-v","error","-select_streams","v:0",
                       "-show_entries","frame=best_effort_timestamp:stream=avg_frame_rate,time_base",
                       "-of","json",path))
    stream,=doc["streams"]
    pts=[F(stream["time_base"])*x["best_effort_timestamp"] for x in doc["frames"]]
    data=ffmpeg("-i",path,"-pix_fmt","gray","-fps_mode","passthrough","-threads","1","-f","rawvideo","-")
    assert len(data)==len(pts)*W*H
    ids=[];glyph=[]
    for i in range(len(pts)):
        frame=data[i*W*H:(i+1)*W*H]
        ids.append(sum(1<<k for k in range(9) if frame[26*W+int((k+.5)*W/9)]>125))
        glyph.append(max(frame[122*W:])>170)
    return pts,ids,glyph,F(stream["avg_frame_rate"])

def project(source,segments,cues):
    return dict(screen=source.name,duration=1.6,style=STYLE,
                segments=[dict(start=a,end=b,rate=r) for a,b,r in segments],
                captions=[dict(start=a,end=b,text=text) for a,b,text in cues])

def expected(projected,segments,cues):
    ids=[];glyph=[]
    for a,b,r in segments:
        a,b,r=map(lambda v:F(str(v)),(a,b,r))
        n=(b-a)*60/r
        assert n.denominator==1
        for i in range(int(n)):
            t=a+F(i,60)*r
            ids.append(projected[int(t*60)])
            glyph.append(any(F(str(x))<=t<F(str(y)) for x,y,_ in cues))
    return ids,glyph

class CaptionedSpeedGrid(unittest.TestCase):
    def test_actual_cfr_vfr_caption_on_off_decimal_and_strict(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            for irregular in (False,True):
                src=d/("vfr.mov" if irregular else "cfr.mov")
                fixture(src,irregular)
                pts,ids,glyph,rate=decode(src)
                self.assertEqual(rate,60)
                self.assertEqual(ids,list(range(N)))
                self.assertFalse(any(glyph))
                self.assertEqual(pts,[F(i*100+(61 if irregular and i%6==1 else
                                              -55 if irregular and i%6==4 else 0),6000)
                                      for i in range(N)])
                ticks=[int(t*60+F(1,2)) for t in pts]
                projected=[ids[bisect_right(ticks,n)-1] for n in range(N)]
                self.assertEqual(projected==ids,not irregular)
                for segments in (DECIMAL,STRICT):
                    for preview in (True,False):
                        for rows in ([],ROWS):
                            with self.subTest(irregular=irregular,segments=segments,
                                              preview=preview,captions=bool(rows)):
                                p,out=d/"project.json",d/"result.mp4"
                                p.write_text(json.dumps(project(src,segments,rows)))
                                run(sys.executable,"-B",CLI,"--project",p,"--output",out,
                                    "--width",W,"--height",H,"--fps",60,
                                    *(["--preview-job","--quality","draft"] if preview else []))
                                tt,got,visible,hz=decode(out);want,show=expected(projected,segments,rows)
                                self.assertEqual(hz,60)
                                self.assertEqual(tt,[F(i,60) for i in range(len(want))])
                                self.assertEqual(got,want)
                                self.assertEqual(visible,show)

    def test_plain_geometry_only_new_caption_flag_and_no_frame_cue(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);src=d/"screen.mov";fixture(src,False)
            streams={"screen":render.probe(src)[0]}
            p=project(src,DECIMAL,[(.001,.002,"NO FRAME")])
            cuts,zooms,caps=render.edits(p,1.6)
            self.assertTrue(render.exact_emitted_speed_cuts(cuts))
            def make(name,style,w=W,h=H,legacy=False):
                tmp=d/name;tmp.mkdir()
                g=render.Graph(tmp,60,cuts)
                g.captioned_emitted_speed_grid=not legacy
                if legacy:g.speed_grid=g.emitted_speed_grid=True
                g.compose({"screen":src},streams,style,zooms,[] if legacy else caps,w,h,False)
                screen=next(line for line in g.lines if line.endswith("[screen]"))
                return "settb=1/120,fps=60" in screen,g.lines
            plain,lines=make("plain",STYLE)
            self.assertTrue(plain)
            self.assertFalse(any("ass=filename" in line for line in lines))
            for name,style,w,h in (
                ("pad",{**STYLE,"padding":.08},W,H),
                ("radius",{**STYLE,"cornerRadius":12},W,H),
                ("border",{**STYLE,"borderWidth":2},W,H),
                ("aspect",{**STYLE,"aspect":"1:1"},W,W),
            ):
                self.assertFalse(make(name,style,w,h)[0],name)
            # The earlier no-caption guard keeps its previous decorated path.
            self.assertTrue(make("legacy-pad",{**STYLE,"padding":.08},legacy=True)[0])
            # Real all-frame-empty captions retain the corrected screen clock
            # without creating a subtitle filter or visible text.
            pj,out=d/"project.json",d/"result.mp4";pj.write_text(json.dumps(p))
            run(sys.executable,"-B",CLI,"--project",pj,"--output",out,
                "--width",W,"--height",H,"--fps",60)
            tt,ids,glyph,rate=decode(out);want,show=expected(list(range(N)),DECIMAL,[(.001,.002,"NO FRAME")])
            self.assertEqual(rate,60)
            self.assertEqual(tt,[F(i,60) for i in range(len(want))])
            self.assertEqual(ids,want)
            self.assertEqual(glyph,show)
            self.assertFalse(any(glyph))

if __name__=="__main__":
    unittest.main()
