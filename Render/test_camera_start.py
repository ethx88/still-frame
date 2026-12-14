"""A late webcam must not obscure the screen before its first sample."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import tempfile
import unittest

from motion import Cut
from render import first_camera_frame
from test_av_sync import decoded_clock
from test_render import CLI, ffmpeg, info, run


class CameraOnset(unittest.TestCase):
    def test_stream_clock_and_edit_boundaries(self):
        stream = dict(codec_name="h264", start_pts=6144, time_base="1/15360", start_time="0.400000")

        def first(cuts, **change):
            return first_camera_frame(Path("camera.mov"), {**stream, **change}, cuts, 60, 90)

        normal = [Cut(0, 1.5, 1, 0)]
        self.assertEqual(first(normal), 24)
        for change in ({"start_pts": None}, {"start_time": None}, {"time_base": "1/0"},
                       {"start_pts": 0}, {"start_time": "0.399"}, {"codec_name": "other"}):
            self.assertEqual(first(normal, **change), 0)
        self.assertEqual(first_camera_frame(Path("camera.mkv"), stream, normal, 60, 90), 0)
        self.assertEqual(first([Cut(.4, 1, 1, 0)]), 0)
        self.assertEqual(first([Cut(.05, 1, 1, 0)]), 21)
        self.assertEqual(first([Cut(.049999, 1, 1, 0)]), 22)
        self.assertEqual(first([Cut(0, .1, 1, 0), Cut(.1, .3, 1, .1), Cut(.6, 1, 1, .1 + .2)]), 18)

    def test_empty_edit_does_not_backfill_face_or_border(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            ffmpeg("-f", "lavfi", "-i", "color=red:s=320x180:r=60:d=1.2", "-c:v", "libx264", folder/"screen.mov")
            cam = folder/"camera.mov"
            ffmpeg("-f", "lavfi", "-itsoffset", "0.4", "-i",
                   "color=lime:s=160x90:r=30:d=0.8,select='not(eq(mod(n,5),2))'",
                   "-fps_mode", "vfr", "-c:v", "libx264", cam)
            pts = [t for t, _ in decoded_clock(cam, "v:0")]
            metadata = info(cam)["streams"][0]
            self.assertEqual(pts[0], Fraction(2, 5))
            self.assertEqual(pts[0], int(metadata["start_pts"])*Fraction(metadata["time_base"]))
            self.assertGreater(len({b-a for a, b in zip(pts, pts[1:])}), 1)
            style = dict(padding=0, cornerRadius=0, showCursor=False, showClicks=False,
                         cameraPosition="top-left", cameraScale=.5, cameraShape="circle",
                         cameraBorderWidth=6, cameraBorderColor="#0000FF")
            for fps, spans, visible in [(30, [(0, 1, 1)], 12), (60, [(0, 1, 1)], 24),
                                         (60, [(0, .2, 1), (.3, .9, 2)], 15),
                                         (30, [(0, .15, .5), (.5, 1, 1)], 9),
                                         (30, [(0, .3, 1)], 9)]:
                with self.subTest(fps=fps, spans=spans):
                    project, out = folder/"project.json", folder/"edit.mp4"
                    cuts = [dict(start=a, end=b, rate=r) for a, b, r in spans]
                    project.write_text(json.dumps(dict(screen="screen.mov", camera=cam.name,
                                                       segments=cuts, duration=1.2, style=style)))
                    run(sys.executable, "-B", CLI, "--project", project, "--output", out,
                        "--width", 320, "--height", 180, "--fps", fps)
                    count = round(fps*sum((b-a)/r for a, b, r in spans))
                    self.assertEqual([t for t, _ in decoded_clock(out, "v:0")],
                                     [Fraction(i, fps) for i in range(count)])
                    rgb = ffmpeg("-i", out, "-an", "-fps_mode", "passthrough",
                                 "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1")
                    for i in range(count):
                        for y, channel in ((51, 1), (8, 2)):  # green center and blue stroke
                            at = ((i*180+y)*320 + 51) * 3
                            self.assertGreater(rgb[at + (channel if i >= visible else 0)], 190, (i, y))


if __name__ == "__main__":
    unittest.main()
