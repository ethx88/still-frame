"""Pointer continuity on exact touching equal-rate splits, not real edits."""
from fractions import Fraction
import json,sys,tempfile,unittest
from pathlib import Path
from motion import Motion,cursor_tracks
from render import edits
from test_render import CLI,ffmpeg,run

POINTS=[(0,.25,.48,'move'),(1.35,.45,.48,'move'),(1.45,.55,.48,'click'),
        (1.56,.55,.48,'move'),(1.64,.8,.48,'move'),(1.74,.55,.48,'move'),
        (2,.55,.48,'hide'),(2.2,.55,.48,'move')]
STYLE=dict(aspect='source',padding=0,cornerRadius=0,shadow=False,
           showCursor=True,showClicks=True,cursorScale=2,cursorSmoothing=.45,
           clickColor='#FF00FF')


def cuts(rows):
    return edits({'segments':[dict(start=a,end=b,rate=r) for a,b,r in rows]},3)[0]


class PointerSplit(unittest.TestCase):
    def test_actual_encoder_pure_split(self):
        # Same source content and speed; before this correction the click
        # ring disappears at the split and the cursor stops interpolating.
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);ffmpeg('-f','lavfi','-i','color=c=0x303030:s=320x180:r=60:d=3',
                              '-c:v','libx264','-pix_fmt','yuv420p','-threads','2',d/'screen.mov')
            (d/'events.json').write_text(json.dumps(dict(events=[
                dict(t=t,x=x,y=y,kind=k) for t,x,y,k in POINTS])))
            for fps in (15,30,60):
                with self.subTest(fps=fps):
                    outs=[]
                    for name,rows in [('one',[(0,3,1)]),('split',[(0,1.6,1),(1.6,3,1)])]:
                        p=dict(screen='screen.mov',events='events.json',duration=3,style=STYLE,
                               segments=[dict(start=a,end=b,rate=r) for a,b,r in rows])
                        spec=d/'project.json';spec.write_text(json.dumps(p))
                        out=d/f'{name}-{fps}.mp4'
                        run(sys.executable,CLI,'--project',spec,'--output',out,
                            '--width',320,'--height',180,'--fps',fps,'--quality','high')
                        outs.append(out.read_bytes())
                    self.assertEqual(outs[0],outs[1])

    def test_original_cut_mapping_and_real_boundaries(self):
        for fps in (15,24,30,60):
            for rows in ([(0,1.6,1),(1.600000001,3,1)],
                         [(0,1.6,1),(1.6,3,2)],[(0,1.6,1),(1.7,3,1)]):
                c=cuts(rows);m=Motion(c,[],fps);n=round(c[-1].stop*fps)
                with self.subTest(fps=fps,rows=rows):
                    old=cursor_tracks(POINTS,c,m,n,320,180,.45)
                    new=cursor_tracks(POINTS,c,m,n,320,180,.45,continuous_splits=True)
                    self.assertEqual(old,new)
        # At an exact same-rate split the event window equals the unsplit
        # window; hide and phase are not reintegrated across genuine edits.
        one=cuts([(0,3,1)]);two=cuts([(0,1.6,1),(1.6,3,1)])
        for fps in (15,30,60):
            a=cursor_tracks(POINTS,one,Motion(one,[],fps),3*fps,320,180,.45)
            b=cursor_tracks(POINTS,two,Motion(two,[],fps),3*fps,320,180,.45,
                            continuous_splits=True)
            for ar,br in zip(a[:2],b[:2]):
                for x,y in zip(ar,br):
                    self.assertAlmostEqual(x[0],y[0],places=6)
                    self.assertAlmostEqual(x[1],y[1],places=6)
            self.assertEqual(a[2],b[2])
            tick=int(Fraction(8,5)*fps)
            self.assertNotEqual(b[1][tick],(-10000,-10000))
            self.assertEqual(b[0][2*fps],(-10000,-10000))

    def test_run_does_not_extend_outside_neighboring_kept_content(self):
        # Multiple exact pieces share one window, but the next real gap
        # or rate change is still a boundary even if only 1 ns is removed.
        points=[(1.45,.55,.48,'click'),(1.56,.55,.48,'move'),
                (1.64,.8,.48,'move'),(1.75,.45,.48,'click'),
                (1.79,.45,.48,'move'),(1.85,.75,.48,'move')]
        for gap,rate in ((.000000001,1),(0,2),(.05,1)):
            rows=[(0,1.6,1),(1.6,1.8,1),(1.8+gap,3,rate)]
            c=cuts(rows)
            for fps in (30,60):
                m=Motion(c,[],fps);n=round(c[-1].stop*fps)
                old=cursor_tracks(points,c,m,n,320,180,.45)
                new=cursor_tracks(points,c,m,n,320,180,.45,continuous_splits=True)
                # Ring crosses only internal touching Split, not genuine edge.
                self.assertNotEqual(new[1][int(Fraction(8,5)*fps)],(-10000,-10000))
                seam=int(Fraction(9,5)*fps)
                self.assertEqual(new[1][seam],(-10000,-10000))
                self.assertEqual(tuple(v[seam:] for v in new),tuple(v[seam:] for v in old))
                # Future event after the original preserved cut cannot pull
                # the preceding cursor across the excluded boundary.
                self.assertAlmostEqual(new[0][seam-1][0],.45*320,places=6)

if __name__=='__main__':
    unittest.main()
