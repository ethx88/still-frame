"""Narrow manual HEVC30 projected-picture lattice; old routes keep their clocks."""
from argparse import Namespace
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import render
from motion import Cut
from test_draft_grid import fixture, decode, W, H
from test_render import binary, CLI, run


STYLE = dict(aspect="source", padding=0, cornerRadius=0, borderWidth=0,
             shadow=False, showCursor=False, showClicks=False,
             showCamera=False, effect="none")
CUTS = [(0,.4,1),(.8,1.6,1)]
THREE = [(.1,.3,1),(.5,.8,1),(1,1.5,1)]


def project(source, spans=CUTS, **extra):
    return dict(screen=source.name, duration=1.6, style=dict(STYLE),
                segments=[dict(start=a,end=b,rate=r) for a,b,r in spans], **extra)


def cuts_of(spans):
    return render.edits(project(Path("screen.mov"),spans),1.6)[0]


class HEVCUnityGrid(unittest.TestCase):
    def test_exact_gapped_original_edges_and_emitted_clock(self):
        gate=render.exact_hevc_unity_cuts
        self.assertTrue(gate(cuts_of(CUTS)))
        self.assertTrue(gate(cuts_of(THREE)))
        for spans in ([(0,1,1)], [(0,.4,1),(.4,.6,1),(.8,1.6,1)],
                      [(0,.400001,1),(.8,1.6,1)], [(0,1/30,1),(.8,1.6,1)],
                      [(0,.4,2),(.8,1.6,1)], [(0,.4,1),(.8,1.6,.5)]):
            with self.subTest(spans=spans):
                self.assertFalse(gate(cuts_of(spans)))
        self.assertFalse(gate([]))
        # A forged offset could emit the same decimal but isn't the original
        # accumulated project clock. A valid 24h endpoint stays bounded.
        self.assertFalse(gate([Cut(0,.4,1,0),Cut(.8,1.6,1,.400000000001)]))
        self.assertTrue(gate([Cut(0,.4,1,0),Cut(86399.5,86400,1,.4)]))
        self.assertFalse(gate([Cut(0,.4,1,0),Cut(86399.5,86400.1,1,.4)]))
        for enable,label,fps,seek in ((True,"screen",30,0),(False,"screen",30,0),
                                      (True,"cam",30,0),(True,"screen",60,0),
                                      (True,"screen",30,1)):
            g=render.Graph(Path("."),fps,cuts_of(CUTS))
            g.hevc_unity_grid=enable;g.seek_seconds=seek
            g.video("0",label,{})
            restored="settb=1/60,fps=30" in g.lines[-1]
            self.assertEqual(restored,enable and label=="screen" and fps==30 and not seek)

    def test_actual_cfr_and_two_irregular_sixty_projection_phases(self):
        # Input frame IDs and physical PTS, not metadata alone, determine
        # the independent initial 60 Hz projection. Preserve VFR holds.
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);cfr=d/"cfr.mov";fixture(cfr)
            for phase in ("cfr","odd","even"):
                source=d/(phase+".mov")
                if phase=="odd":
                    fixture(source,irregular=True)
                elif phase=="even":
                    run(binary("ffmpeg"),"-v","error","-nostdin","-i",cfr,
                        "-vf","settb=1/6000,setpts='N*100+if(eq(N,95),0,if(eq(mod(N,6),2),61,if(eq(mod(N,6),5),-55,0)))'",
                        "-fps_mode","passthrough","-enc_time_base","1/6000",
                        "-video_track_timescale","6000","-bsf:v","setts=duration=100",
                        "-threads","1","-c:v","libx264","-bf","0","-pix_fmt","yuv420p",source)
                pts,ids,rate=decode(source)
                self.assertEqual(rate,60)
                self.assertEqual(ids,list(range(96)))
                self.assertEqual(len(set(b-a for a,b in zip(pts,pts[1:])))==1,phase=="cfr")
                ticks=[int(t*60+F(1,2)) for t in pts]
                projected=[ids[bisect_right(ticks,n)-1] for n in range(96)]
                self.assertEqual(projected==ids,phase=="cfr")
                for spans in (CUTS,THREE):
                    want=[projected[j] for a,b,_ in spans for j in
                          range(int(F(str(a))*60),int(F(str(b))*60),2)]
                    p,out=d/"project.json",d/"out.mp4"
                    p.write_text(json.dumps(project(source,spans)))
                    for codec in ("hevc","h264"):
                        with self.subTest(phase=phase,spans=spans,codec=codec):
                            run(sys.executable,"-B",CLI,"--project",p,"--output",out,
                                "--width",W,"--height",H,"--fps",30,"--codec",codec)
                            ss,actual,hz=decode(out)
                            self.assertEqual(hz,30)
                            self.assertEqual(ss,[F(i,30) for i in range(len(want))])
                            self.assertEqual(actual,want)

    def test_render_admission_does_not_expand_other_paths(self):
        # Observe the actual composed graph at the encode boundary; no
        # encoder is invoked in this guard test. The actual decoder test
        # above and retained external media tests separately encode.
        class Observed(Exception):
            pass
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);src=d/"screen.mov";fixture(src)
            (d/"events.json").write_text(json.dumps({"events":[]}))
            p=d/"project.json"
            def inspect(*,style=None,spans=CUTS,extra=None,width=W,height=H,
                        fps=30,codec="hevc",preview=False,gif=False,quality="high"):
                model=project(src,spans,**(extra or {}))
                model["style"].update(style or {})
                p.write_text(json.dumps(model))
                observed=[]
                def observe(g,*args,**kw):
                    observed.append((g.hevc_unity_grid,any(x.endswith("[screen]") and
                                    "settb=1/60,fps=30" in x for x in g.lines)))
                    raise Observed()
                with patch.object(render,"encode",observe),self.assertRaises(Observed):
                    render.render(Namespace(project=p,output=d/("result.gif" if gif else "result.mp4"),
                        width=width,height=height,fps=fps,codec=codec,quality="draft" if preview else quality,
                        preview_job=preview,progress=False))
                self.assertEqual(len(observed),1)
                return observed[0]
            self.assertEqual(inspect(),(True,True))
            self.assertEqual(inspect(codec="h264"),(False,True)) # original plain grid
            for kw in (dict(fps=60),dict(fps=24),dict(gif=True,fps=15),dict(preview=True),dict(quality="draft"),
                       dict(style={"effect":"warm"}),dict(style={"padding":.1}),
                       dict(style={"cornerRadius":8}),dict(style={"borderWidth":4}),
                       dict(style={"showCursor":True}),dict(style={"showClicks":True}),
                       dict(width=128,height=96),dict(extra={"events":"events.json"}),
                       dict(extra={"camera":"camera.mov"}),
                       dict(extra={"mic":"mic.m4a"},style={"micVolume":0}),
                       dict(extra={"captions":[dict(start=.1,end=.3,text="QA")]}),
                       dict(extra={"zooms":[dict(start=.1,end=.3,x=.5,y=.5,scale=1.2)]}),
                       dict(extra={"masks":[dict(start=.1,end=.3,kind="solid",color="#000000",
                                                strength=1,x=.1,y=.1,width=.3,height=.3)]})):
                with self.subTest(kw=kw):
                    self.assertEqual(inspect(**kw),(False,False))
            # The final exact cut predicate gates only the new insertion;
            # initial asset/geometry eligibility may still be true.
            for spans in ([(0,1,1)],[(0,.4,1),(.4,1.6,1)],
                          [(0,.400001,1),(.8,1.6,1)],[(0,.4,1),(.8,1.6,2)]):
                with self.subTest(spans=spans):
                    self.assertEqual(inspect(spans=spans),(True,False))


if __name__=="__main__":
    unittest.main()
