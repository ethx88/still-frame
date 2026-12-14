"""Decode v0.2 renders and check masks, source mapping and framing in pixels."""
import json
import math
from pathlib import Path
import statistics
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from test_render import CLI, ffmpeg, info, rgb, run
from render import spans
from visuals import parse_masks, validate_style


def box(kind="solid", **kwargs):
    return {"start": .5, "end": 2.5, "kind": kind, "x": .1, "y": .1,
            "width": .3, "height": .5, **kwargs}


class Visuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="stillframe_visual_")
        cls.base = b = Path(cls.temp.name)
        ffmpeg("-f", "lavfi", "-i", "color=c=0x155d84:s=320x180:d=3:r=30,"
               "drawbox=x=160:y=0:w=160:h=180:color=0x666666:t=fill,"
               "drawgrid=w=12:h=12:t=4:color=white", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", b/"screen.mov")
        (b/"events.json").write_text(json.dumps({"events": [
            {"kind": "click", "t": .32, "x": .5, "y": .5}
        ]}), encoding="utf8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def render(self, name, **edits):
        file = self.base / "input.json"
        project = {"screen": "screen.mov", "duration": 3,
                   "style": {"cornerRadius": 0, "padding": 0}, **edits}
        file.write_text(json.dumps(project), encoding="utf8")
        out = self.base / (name + ".mp4")
        run(sys.executable, CLI, "--project", file, "--output", out, "--width", 320,
            "--height", 180, "--fps", 30)
        data = ffmpeg("-i", out, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1")
        n = 320*180*3
        self.assertEqual(len(data), n*int(info(out)["streams"][0]["nb_frames"]))
        return [memoryview(data)[i:i+n] for i in range(0, len(data), n)]

    def test_solid_tracks_zoom_speed_cut_and_overlapping_blur(self):
        samples = self.render("cover",
            segments=[{"start": .25, "end": 1.25, "rate": 1},
                      {"start": 1.75, "end": 2.75, "rate": 2}],
            zooms=[{"start": 0, "end": 3, "x": .25, "y": .5, "scale": 2}],
            masks=[box(start=.75, end=2.25, x=.19, y=.38, width=.12,
                       height=.24, color="#FF0022", strength=0),
                   box("blur", x=.2, y=.4, width=.12, height=.23),
                   box(start=1.3, end=1.7, x=0, y=0, width=1, height=1, color="#00FF00")])
        self.assertEqual(len(samples), 45)
        for i, pixels in enumerate(samples):
            r, g, b = rgb(pixels, 160, 90)
            if 15 <= i < 38:
                # Protected from output .5..1.25. The center of x=.25 now
                # maps to x=.50, not the original 80px source coordinate.
                self.assertTrue(r > 205 and g < 60 and b < 90, (i, r, g, b))
                self.assertLess(rgb(pixels, 80, 90)[0] - rgb(pixels, 80, 90)[2], 90)
            else:
                self.assertLess(r-b, 100, (i, r, g, b))
            self.assertLess(g - max(r, b), 100, "A mask on a removed span survived.")

    def test_blur_and_highlight_are_local_and_time_limited(self):
        video = self.render("blur", masks=[box("blur", strength=1),
                            box("highlight", x=.5, strength=1, color="#FF5F00")])
        def deviation(frame, x):
            return statistics.pstdev(rgb(frame, col, y)[0]
                                     for y in range(30,92) for col in range(x, x+58))
        self.assertGreater(deviation(video[2], 50), 70)
        self.assertLess(deviation(video[32], 50), 12)
        self.assertGreater(deviation(video[85], 50), 70)
        self.assertGreater(deviation(video[32], 180), 55)
        red = rgb(video[32], 161, 56)
        self.assertGreater(red[0]-red[2], 100)
        plain = rgb(video[85], 161, 56)
        self.assertLess(max(plain)-min(plain), 30)

    def test_framing_palette_and_click(self):
        video = self.render("frame", events="events.json",
            style={"padding": .1, "cornerRadius": 14, "shadow": False,
                   "background": "#FF0000", "backgroundGradient": "#0000FF",
                   "borderWidth": 7, "borderColor": "#00FF00", "effect": "mono",
                   "showCursor": False, "clickColor": "#FF0000", "cursorScale": 3})
        frame = video[12]
        self.assertGreater(rgb(frame, 5, 5)[0], 210)
        self.assertGreater(rgb(frame, 314, 174)[2], 210)
        self.assertGreater(rgb(frame, 35, 90)[1], 205)
        self.assertLess(rgb(frame, 32, 18)[1], 100)
        rgb_in = rgb(frame, 85, 65)
        self.assertLess(max(rgb_in)-min(rgb_in), 17)
        self.assertGreater(sum(rgb(frame, x, y)[0] - rgb(frame, x, y)[2] > 95
                               for x in range(136, 185) for y in range(66, 115)), 6)

    def test_warm_and_shadow(self):
        video = self.render("warm", style={"padding": .1, "cornerRadius": 0,
                             "background": "#EEEEEE", "shadow": True, "effect": "warm"})
        frame = video[0]
        self.assertLess(rgb(frame, 180, 165)[0] + 15, rgb(frame, 180, 179)[0])
        center = rgb(frame, 214, 90)
        self.assertGreater(center[0]-center[2], 12)

    def test_fail_closed_inputs(self):
        for patch in ({"width": 0}, {"y": .75}, {"strength": math.nan}, {"x": 1},
                      {"kind": "fake"}, {"height": -.01}, {"color": "#112233AA"}):
            with self.assertRaises(ValueError):
                parse_masks(spans([{**box(), **patch}], 3))
        for bad in ({"effect": "bogus"}, {"shadow": 1}, {"backgroundGradient": ["#000000"]},
                    {"clickColor": "yellow"}, {"borderColor": "#112233,negate"}):
            with self.assertRaises(ValueError):
                validate_style(bad)
        self.assertEqual(len(parse_masks(spans([box()] * 64, 3))), 64)
        with self.assertRaises(ValueError):
            parse_masks(spans([box()] * 65, 3))


if __name__ == "__main__":
    unittest.main(verbosity=2)
