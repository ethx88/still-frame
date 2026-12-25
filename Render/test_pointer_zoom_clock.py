"""Align output-frame cursor and ring projection with the zoompan branch."""
from fractions import Fraction
import json
import math
from pathlib import Path
import tempfile
import sys
import unittest

from motion import Motion, cursor_tracks
from render import edits
from test_render import CLI, ffmpeg, run

CUTS = [dict(start=a,end=b,rate=r) for a,b,r in
        [(0,.8,1),(1.2,2.8,2),(3,3.6,.5),(4,4.8,1)]]
ZOOMS = [dict(start=a,end=b,x=x,y=.5,scale=1.6) for a,b,x in
         [(2.85,3.9,.35),(3.65,4.8,.65)]]
POINT = (.55,.48)
EVENTS = [(0,*POINT,'move'),(3.5,*POINT,'click'),(4,*POINT,'click')]
STYLE = dict(aspect='source',padding=0,cornerRadius=0,shadow=False,
             cursorScale=2,cursorSmoothing=0,clickColor='#FF00FF')
# At the exact 2.8 output seam, source time 4 begins the second zoom
# already on its scale plateau. The prior zoom centered at .35 must not
# be applied to a source cursor or click at this tick.
EXPECTED = (.5+(.55-.65)*1.6)*320


def pixels(frame, color):
    if color == 'green':
        predicate = lambda r,g,b: g>180 and r<100 and b<100
    else:
        predicate = lambda r,g,b: r>145 and b>145 and g<105
    return [i%320 for i,(r,g,b) in enumerate(zip(frame[::3],frame[1::3],frame[2::3]))
            if predicate(r,g,b)]


class PointerZoomClock(unittest.TestCase):
    def test_seam_uses_rendered_zoom_branch(self):
        cuts,zooms,_=edits({'segments':CUTS,'zooms':ZOOMS},5)
        self.assertGreater(cuts[-1].offset,2.8)
        for fps in (15,24,30,60):
            motion=Motion(cuts,zooms,fps)
            n=round(cuts[-1].stop*fps)
            cursor,ring,_=cursor_tracks(EVENTS,cuts,motion,n,320,180,0)
            tick=math.ceil(Fraction(14,5)*fps)
            with self.subTest(fps=fps):
                self.assertGreater(cursor[tick-1][0],225)
                self.assertAlmostEqual(cursor[tick][0],EXPECTED,places=6)
                self.assertEqual(cursor[tick],ring[tick])
                self.assertLess(cursor[tick+1][0],130)
                # Non-frame click geometry (camera routing) stays continuous.
                self.assertGreater(motion.project(POINT,2.8,320,180)[0],225)

    def test_collapsed_window_never_changes_a_rendered_frame(self):
        # A zoom entirely between output ticks must not enter the frame
        # overlay. Both its boundaries quantize to the same output frame;
        # zoompan has already selected the later branch at that index.
        cuts, zooms, _ = edits({"segments":[{"start":0,"end":2,"rate":1}],
            "zooms":[{"start":.3+.0000000001,"end":.3+.0000000002,
                      "x":.1,"y":.5,"scale":3}]},2)
        for fps in (15,30,60):
            motion=Motion(cuts,zooms,fps)
            pointer, halo, _ = cursor_tracks([(0,*POINT,'click')],cuts,motion,
                                             2*fps,320,180,0)
            self.assertEqual(pointer,[(POINT[0]*320,POINT[1]*180)]*(2*fps))
            # The existing continuous geometry is still independent of the
            # render frame gate.
            self.assertNotEqual(motion.project(POINT,.30000000015,320,180),pointer[0])

    def test_real_encoder_centers_ring_on_source_marker(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            ffmpeg('-f','lavfi','-i',
                   'color=c=0x202020:s=320x180:r=60:d=5,drawbox=x=172:y=82:w=9:h=9:color=lime:t=fill',
                   '-c:v','libx264','-pix_fmt','yuv420p','-threads','2',d/'screen.mov')
            (d/'events.json').write_text(json.dumps(dict(events=[dict(t=t,kind=k,x=x,y=y)
                for t,x,y,k in EVENTS])))
            (d/'project.json').write_text(json.dumps(dict(screen='screen.mov',events='events.json',
                duration=5,segments=CUTS,zooms=ZOOMS,style=STYLE)))
            for fps in (15,30,60):
                with self.subTest(fps=fps):
                    out=d/f'{fps}.mp4'
                    run(sys.executable,CLI,'--project',d/'project.json','--output',out,
                        '--width',320,'--height',180,'--fps',fps,'--quality','high')
                    raw=ffmpeg('-i',out,'-an','-threads',1,'-f','rawvideo','-pix_fmt','rgb24','-')
                    size=320*180*3;tick=int(Fraction(14,5)*fps)
                    frame=raw[tick*size:(tick+1)*size]
                    green,ring=pixels(frame,'green'),pixels(frame,'ring')
                    self.assertGreater(len(green),10)
                    self.assertGreater(len(ring),5)
                    self.assertLess(abs(sum(green)/len(green)-EXPECTED),8)
                    self.assertLess(abs(sum(ring)/len(ring)-EXPECTED),10)


if __name__=='__main__':
    unittest.main()
