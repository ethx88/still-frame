"""Decoded-pixel checks for moving masks and conservative loss handling."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from render import spans
from visuals import parse_masks
from test_render import CLI, ffmpeg, run


def moving(kind="solid", **props):
    keys = [{"t": i/60, "x": .05+.25*i/60, "y": 78/180} for i in range(181)]
    # The initial selection is in the middle of the source; passing this test
    # requires the mask to move before the anchor and after the cut.
    return {"kind": kind, "start": 0, "end": 3, "x": .3, "y": 78/180,
            "width": .1, "height": 24/180, "color": "#00FF00",
            "tracking": {"keyframes": keys, "lost": [
                {"start": .75, "end": 1.05}, {"start": 2.05, "end": 2.3}]},
            **props}


def parsed(*masks, duration=3):
    return parse_masks(spans(list(masks), duration))


def key(t, x):
    return {"t": t, "x": x, "y": .1}


class Tracking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="Motion coverage ")
        cls.root = Path(cls.temp.name)
        # A bright red target travels 240 pixels; all other pixels are blue
        # or white. Zoom and speed changes should never separate it from a mask.
        ffmpeg("-f", "lavfi", "-i",
               "color=c=0x2366CC:s=320x180:r=60:d=3,drawgrid=w=12:h=12:t=3:c=white",
               "-f", "lavfi", "-i", "color=c=red:s=32x24:r=60:d=3", "-filter_complex",
               "[0:v][1:v]overlay=x='16+80*t':y=78", "-c:v", "libx264", "-crf", 10,
               "-pix_fmt", "yuv420p", cls.root/"screen.mov")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def render(self, masks, **edits):
        p = {"duration": 3, "screen": "screen.mov", "style": {"padding": 0, "cornerRadius": 0},
             "segments": [{"start": .2, "end": 1.2, "rate": 1.25},
                          {"start": 1.8, "end": 2.8, "rate": .5}],
             "zooms": [{"start": .1, "end": 2.9, "x": .5, "y": .5, "scale": 1.2}],
             "masks": masks, **edits}
        inp, out = self.root/"project.json", self.root/"out.mp4"
        inp.write_text(json.dumps(p), encoding="utf8")
        run(sys.executable, CLI, "--project", inp, "--output", out,
            "--width", 320, "--height", 180, "--fps", 30)
        data = ffmpeg("-i", out, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1")
        size = 320*180*3
        self.assertEqual(len(data), 84*size)
        return [data[i:i+size] for i in range(0, len(data), size)]

    def test_moving_solid_all_frames_across_cut_rate_zoom(self):
        sample = self.render([moving()])
        # Output losses .44..68, 1.30..1.80; all touching frames are covered.
        losses = set(range(13, 21)) | set(range(39, 54))
        for i, frame in enumerate(sample):
            if i in losses:
                self.assertLess(max(frame), 22, i)
                continue
            stripe = frame[320*90*3:320*91*3]
            points = tuple(zip(stripe[::3], stripe[1::3], stripe[2::3]))
            green = [x for x,(r,g,b) in enumerate(points) if g-max(r,b) > 95]
            self.assertGreater(len(green), 34, i)
            if i == 0:
                self.assertLess(max(green), 90)  # Before the user's anchor
            if i == 83:
                self.assertGreater(min(green), 210)
            # Search every pixel for the source target, not just its expected
            # center: a misaligned mask may leak one edge while passing a probe.
            self.assertFalse(any(r > 155 and r-max(g,b)>90 for r,g,b in
                                 zip(frame[::3],frame[1::3],frame[2::3])), i)

    def test_blur_blackout_and_highlight_omission(self):
        blur, accent = self.render([moving("blur")]), self.render([moving("highlight")])
        losses = set(range(13, 21)) | set(range(39, 54))
        for i, (b, h) in enumerate(zip(blur, accent)):
            stripe = h[320*90*3:320*91*3]
            green = sum(g - max(r,b0)>85 for r,g,b0 in zip(stripe[::3],stripe[1::3],stripe[2::3]))
            self.assertGreater(max(h), 180, i)
            if i in losses:
                self.assertLess(max(b), 22, i)
                self.assertEqual(green, 0, i)
            elif i in (2, 28, 72):
                self.assertGreater(max(b), 180)
                self.assertGreater(green, 0)
                # A real blurred patch is visibly different from the solid
                # red center of the same source target under an outline.
                bline = b[320*90*3:320*91*3]
                self.assertGreater(sum(abs(c1-c2) for c1,c2 in zip(bline,stripe)), 800)

    def test_missing_run_is_full_frame_loss(self):
        single = moving(tracking={"keyframes": [key(.2, .1), key(2.9, .6)],
                        "lost": [{"start": .5, "end": .8}, {"start": 2.3, "end": 2.5}]})
        frames = self.render([single])
        # No trustworthy key in [.8, 2.3): never interpolate across gaps.
        self.assertTrue(all(max(f) < 22 for f in frames[8:65]))
        wholly = moving("blur", tracking={"keyframes": [],
                          "lost": [{"start": 0, "end": 1}, {"start": 1, "end": 3}]})
        self.assertTrue(all(max(f) < 22 for f in self.render([wholly])))

    def test_interpolation_ignores_gap_placeholders(self):
        track = parsed(moving(tracking={"keyframes": [key(0, .1), key(1, .3),
                       key(1.1, .7), key(1.5, .8), key(2, .4), key(3, .6)],
                       "lost": [{"start": 1.1, "end": 2}]}))[0].tracking
        self.assertAlmostEqual(track.point(.5)[0], .2)
        self.assertAlmostEqual(track.point(1.05)[0], .3)
        self.assertIsNone(track.point(1.1))
        self.assertIsNone(track.point(1.8))
        self.assertAlmostEqual(track.point(2)[0], .4)
        self.assertAlmostEqual(track.point(2.5)[0], .5)

    def test_invalid_document_never_falls_back_to_unmasked_render(self):
        for invalid in (None, {}, {"keyframes":[]},
                        {"keyframes":[key(2,.2), key(1,.2)]},
                        {"keyframes":[key(1,.2), key(1,.3)]},
                        {"keyframes":[key(1,.91)]}, {"keyframes":[key(float("nan"),.4)]},
                        {"keyframes":[key(1,.2)], "lost":[{"start":2,"end":3},{"start":1,"end":2}]}):
            with self.assertRaises(ValueError):
                parsed(moving(tracking=invalid))
        with self.assertRaises(ValueError):
            parsed(*[moving() for _ in range(9)])
        with self.assertRaises(ValueError):
            parsed(moving(end=100), duration=100)
        p = self.root/"bad.json"
        p.write_text(json.dumps({"screen":"screen.mov","masks":[moving(tracking=None)]}))
        dest = self.root/"untouched.mp4"
        dest.write_bytes(b"prior export")
        proc = subprocess.run([sys.executable, CLI, "--project", str(p), "--output", str(dest)],
                              capture_output=True, timeout=10)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(dest.read_bytes(), b"prior export")


if __name__ == "__main__":
    unittest.main(verbosity=2)
