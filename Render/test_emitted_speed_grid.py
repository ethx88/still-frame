"""Exact emitted-clock exception for real mixed 1x/2x project cuts."""
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile
import unittest

import render
from motion import Cut
from test_draft_grid import fixture, decode, STYLE, W, H
from test_render import CLI, run


def project_cuts(segments):
    p = dict(segments=[dict(start=a, end=b, rate=r) for a, b, r in segments])
    return render.edits(p, max(b for _, b, _ in segments))[0]


class EmittedSpeedGrid(unittest.TestCase):
    def test_actual_accumulation_and_forged_offset_rejected(self):
        exact = getattr(render, "exact_emitted_speed_cuts", lambda _cuts: False)
        cuts = project_cuts([(0, 1.2, 1), (1.8, 3, 2), (3.6, 4.8, 1)])
        self.assertEqual(str(cuts[2].offset), "1.7999999999999998")
        self.assertEqual(render.fmt(cuts[2].offset), "1.8")
        self.assertFalse(render.exact_speed_cuts(cuts))
        self.assertTrue(exact(cuts))
        for bad in (
            [Cut(0, .2, 1, 0), Cut(.4, .8, 2, .20000000000000004)],
            [*cuts[:2], Cut(3.6, 4.8, 1, 1.8)],  # rounded but not original recurrence
            project_cuts([(0, 1.200001, 1), (1.8, 3, 2), (3.6, 4.8, 1)]),
            project_cuts([(0, .2, 1), (.4, .45, 2)]),  # half output tick
            project_cuts([(0, .2, .5), (.4, .8, 2)]),
            project_cuts([(0, .2, 1), (.4, .8, 4)]),
            project_cuts([(0, .2, 2), (.4, .8, 2)]),
            project_cuts([(0, .2, 1), (86400, 86400.2, 2)]),
        ):
            self.assertFalse(exact(bad), bad)

    def test_separate_graph_guard_preserves_legacy(self):
        cuts = project_cuts([(0, 1.2, 1), (1.8, 3, 2), (3.6, 4.8, 1)])
        exact = project_cuts([(0, 1.25, 1), (1.75, 3.25, 2), (3.75, 5, 1)])
        def clock(cuts=cuts, fps=60, label="screen", speed=True, emitted=True, seek=0):
            g = render.Graph(Path("."), fps, cuts)
            g.speed_grid, g.emitted_speed_grid, g.seek_seconds = speed, emitted, seek
            g.video("0", label, {"width": W, "height": H})
            return "settb=1/120,fps=60" in g.lines[-1]
        self.assertTrue(clock())
        self.assertTrue(clock(cuts=exact, emitted=False))  # old strict route
        for args in (dict(fps=30), dict(label="cam"), dict(speed=False),
                     dict(emitted=False), dict(seek=1)):
            self.assertFalse(clock(**args), args)

    def test_actual_projected_cfr_vfr(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            segments = [dict(start=0, end=.1, rate=1), dict(start=.2, end=.9, rate=2),
                        dict(start=1, end=1.1, rate=1)]
            cuts, _, _ = render.edits(dict(segments=segments), 1.6)
            self.assertFalse(render.exact_speed_cuts(cuts))
            for irregular in (False, True):
                src = root / ("vfr.mov" if irregular else "cfr.mov")
                fixture(src, irregular=irregular)
                pts, ids, avg = decode(src)
                self.assertEqual(avg, 60)
                ticks = [int(t * 60 + F(1, 2)) for t in pts]
                projected = [ids[bisect_right(ticks, n) - 1] for n in range(96)]
                if irregular:
                    self.assertNotEqual(projected, ids)
                wanted = projected[:6] + projected[12:54:2] + projected[60:66]
                for preview in (True, False):
                    with self.subTest(irregular=irregular, preview=preview):
                        project, output = root / "project.json", root / "result.mp4"
                        project.write_text(json.dumps(dict(screen=src.name, duration=1.6,
                            segments=segments, style=STYLE)))
                        run(sys.executable, "-B", CLI, "--project", project, "--output", output,
                            "--width", W, "--height", H, "--fps", 60,
                            *(["--preview-job", "--quality", "draft"] if preview else []))
                        got_pts, got_ids, got_rate = decode(output)
                        self.assertEqual(got_rate, 60)
                        self.assertEqual(got_pts, [F(i, 60) for i in range(len(wanted))])
                        self.assertEqual(got_ids, wanted)


if __name__ == "__main__":
    unittest.main()
