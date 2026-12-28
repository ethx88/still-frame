"""Restore a precisely representable projected mixed-speed 60 Hz output clock."""
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import tempfile
import sys
import unittest

import render
from motion import Cut
from visuals import Mask
from test_draft_grid import fixture, decode, STYLE, W, H
from test_render import CLI, run


class SpeedGrid(unittest.TestCase):
    def test_exact_cut_and_graph_scope(self):
        cuts = [Cut(.05, .25, 1, 0), Cut(.35, .85, 2, .2),
                Cut(1.05, 1.45, .5, .45)]
        exact = getattr(render, "exact_speed_cuts", lambda _cuts: False)
        self.assertTrue(exact(cuts))
        for bad in (
            cuts[:1],
            [Cut(0, .2, 1, 0), Cut(.4, .8, 1, .2)],
            [Cut(0, .2, 1, 0), Cut(.4, .45, 2, .2)], # half output tick
            [Cut(0, .2, 1, 0), Cut(.400001, .8, 2, .2)],
            [Cut(0, .200000001, 1, 0), Cut(.4, .8, 2, .200000001)],
            [Cut(0, .2, 1, 0), Cut(.4, .8, 1.5, .2), Cut(1, 1.2, 2, .4)],
            [Cut(0, .2, 1, 0), Cut(.4, .8, 2, .20000000000000004)],
        ):
            self.assertFalse(exact(bad), bad)
        def clock(fps=60, label="screen", enabled=True, seek=0, masked=False):
            g = render.Graph(Path("."), fps, cuts)
            g.speed_grid = enabled
            g.seek_seconds = seek
            if masked:
                g.masks = [Mask(.05, .25, "solid", "#000000", 1, .1, .1, .2, .2)]
            g.video("0", label, {"width": W, "height": H})
            return "settb=1/120,fps=60" in g.lines[-1]
        self.assertTrue(clock())
        for options in (dict(fps=30), dict(label="cam"), dict(enabled=False),
                        dict(seek=1), dict(masked=True)):
            self.assertFalse(clock(**options), options)

    def test_mixed_four_exact_scope(self):
        exact = getattr(render, "exact_mixed_four_cuts", lambda _cuts: False)
        cuts = [Cut(0, .4, 1, 0), Cut(.6, 1.4, 4, .4)]
        self.assertTrue(exact(cuts))
        for bad in (
            cuts[:1],
            [Cut(0, .4, 4, 0), Cut(.6, 1.4, 4, .1)],
            [Cut(0, .4, 1, 0), Cut(.6, 1.4, 2, .4)],
            [Cut(0, .4, 1, 0), Cut(.6, 1.4, 1.5, .4)],
            [Cut(0, .4, 1, 0), Cut(.600001, 1.4, 4, .4)],
            [Cut(0, .4, 1, 0), Cut(.6, 1.45, 4, .4)],
            [Cut(0, .4, 1, 0), Cut(.6, 1.4, 4, .4000000000000001)],
            [Cut(0, .4, 1, 0), Cut(86400, 86400.4, 4, .4)],
        ):
            self.assertFalse(exact(bad), bad)
        def clock(fps=60, label="screen", enabled=True, seek=0, masked=False):
            g = render.Graph(Path("."), fps, cuts)
            g.speed_grid = True
            g.four_grid = enabled
            g.seek_seconds = seek
            if masked:
                g.masks = [Mask(0, .4, "solid", "#000000", 1, .1, .1, .2, .2)]
            g.video("0", label, {"width": W, "height": H})
            return "settb=1/240,fps=60" in g.lines[-1]
        self.assertTrue(clock())
        for options in (dict(fps=30), dict(label="cam"), dict(enabled=False),
                        dict(seek=1), dict(masked=True)):
            self.assertFalse(clock(**options), options)

    def test_mixed_four_actual_projected_ids(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cuts = [dict(start=0,end=.4,rate=1),dict(start=.6,end=1.4,rate=4)]
            for irregular in (False, True):
                source = root/("vfr-four.mov" if irregular else "cfr-four.mov")
                fixture(source, irregular=irregular)
                pts, ids, avg = decode(source)
                self.assertEqual(avg, 60)
                self.assertEqual(ids, list(range(96)))
                ticks = [int(t*60+F(1,2)) for t in pts]
                projected = [ids[bisect_right(ticks, t)-1] for t in range(96)]
                if irregular:
                    self.assertNotEqual(projected, ids)
                # After rescaling each 4x projected source tick with the
                # exact output time, the last sample before the half-tick
                # boundary is the +1 source tick, not +2.
                wanted = projected[0:24] + projected[37:84:4]
                for preview in (True, False):
                    with self.subTest(irregular=irregular, preview=preview):
                        project, out = root/"four.json", root/"four.mp4"
                        project.write_text(json.dumps(dict(screen=source.name, duration=1.6,
                                                           segments=cuts, style=STYLE)))
                        run(sys.executable,"-B",CLI,"--project",project,"--output",out,
                            "--width",W,"--height",H,"--fps",60,
                            *(["--preview-job","--quality","draft"] if preview else []))
                        got_pts, got_ids, got_rate = decode(out)
                        self.assertEqual(got_rate,60)
                        self.assertEqual(got_pts,[F(i,60) for i in range(len(wanted))])
                        self.assertEqual(got_ids,wanted)

    def test_actual_cfr_and_exact_average_vfr_projected_ids(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            event = root/"events.json"
            event.write_text(json.dumps({"events":[{"kind":"click","t":.51,"x":.5,"y":.5}]}))
            cuts = [dict(start=.05,end=.25,rate=1),dict(start=.35,end=.85,rate=2),
                    dict(start=1.05,end=1.45,rate=.5)]
            for irregular in (False, True):
                source = root/("vfr.mov" if irregular else "cfr.mov")
                fixture(source, irregular=irregular)
                pts, ids, avg = decode(source)
                self.assertEqual(avg, 60)
                self.assertEqual(ids, list(range(96)))
                if irregular:
                    self.assertGreater(len(set(b-a for a,b in zip(pts,pts[1:]))), 2)
                # Independent decode-PTS quantization, last frame at a tie.
                ticks = [int(t*60+F(1,2)) for t in pts]
                projected = [ids[bisect_right(ticks, t)-1] for t in range(96)]
                wanted = (projected[3:15] + projected[21:51:2] +
                          [v for v in projected[63:87] for _ in range(2)])
                if irregular:
                    self.assertNotEqual(projected, ids)
                for preview in (True, False):
                    with self.subTest(irregular=irregular, preview=preview):
                        project, out = root/"p.json", root/"p.mp4"
                        p = dict(screen=source.name,duration=1.6,segments=cuts,style=STYLE)
                        # Existing inactive-event contract is explicit.
                        if irregular:
                            p["events"] = event.name
                        project.write_text(json.dumps(p))
                        run(sys.executable,"-B",CLI,"--project",project,"--output",out,
                            "--width",W,"--height",H,"--fps",60,
                            *(["--preview-job","--quality","draft"] if preview else []))
                        got_pts, got_ids, got_rate = decode(out)
                        self.assertEqual(got_rate,60)
                        self.assertEqual(got_pts,[F(i,60) for i in range(len(wanted))])
                        self.assertEqual(got_ids,wanted)


if __name__ == "__main__":
    unittest.main()
