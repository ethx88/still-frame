#!/usr/bin/env python3
"""Run the real CLI and decode its output. No Mac, camera or microphone needed."""
import array
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from motion import Cut, Motion, Zoom
from render import binary

CLI = str(Path(__file__).resolve().with_name("render.py"))


def run(*args):
    result = subprocess.run(list(map(str, args)), capture_output=True, timeout=100)
    if result.returncode:
        raise AssertionError(result.stderr.decode(errors="replace"))
    return result.stdout


def ffmpeg(*args):
    return run(binary("ffmpeg"), "-nostdin", "-y", "-loglevel", "error", *args)


def info(path):
    return json.loads(run(binary("ffprobe"), "-v", "error", "-show_streams",
                          "-show_format", "-of", "json", path))


def frame(path, time):
    return ffmpeg("-ss", time, "-i", path, "-frames:v", "1", "-f", "rawvideo",
                  "-pix_fmt", "rgb24", "pipe:1")


def rgb(data, x, y):
    i = (320*y+x)*3
    return tuple(data[i:i+3])


def tone(pcm, hz):
    a = sum(v * math.cos(2*math.pi*hz*i/8000) for i, v in enumerate(pcm))
    b = sum(v * math.sin(2*math.pi*hz*i/8000) for i, v in enumerate(pcm))
    return 2*math.hypot(a, b)/len(pcm)


class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="Stillframe thử ' ")
        cls.base = b = Path(cls.temp.name)
        # First 1.5 s: left blue, right bright green. Remainder: red.
        ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=320x180:d=3:r=30,"
               "drawbox=x=160:y=0:w=160:h=180:color=lime:t=fill,"
               "drawbox=x=0:y=0:w=320:h=180:color=red:t=fill:enable='gte(t,1.5)'",
               "-f", "lavfi", "-i", "sine=f=440:d=3:r=48000", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", "-c:a", "aac", b/"screen.mov")
        ffmpeg("-f", "lavfi", "-i", "color=c=magenta:s=160x90:r=24:d=2.2",
               "-c:v", "libx264", b/"camera.mov")
        ffmpeg("-f", "lavfi", "-i", "sine=f=880:d=2.5:r=48000", "-c:a", "aac", b/"mic.m4a")
        mouse = [{"t": 0, "kind": "move", "x": .25, "y": .5},
                 {"t": .5, "kind": "click", "x": .25, "y": .5},
                 {"t": .85, "kind": "hide", "x": .25, "y": .5}]
        (b/"events.json").write_text(json.dumps({"events": mouse}), encoding="utf8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def export(self, name, project, *flags):
        file = self.base / "project.json"
        file.write_text(json.dumps({"screen": "screen.mov", "duration": 3, **project}), encoding="utf8")
        out = self.base / name
        result = run(sys.executable, CLI, "--project", file, "--output", out, "--progress", *flags)
        log = list(map(json.loads, result.splitlines()))
        self.assertTrue(all(0 <= v["progress"] <= 1 for v in log[:-1]))
        self.assertEqual(log[-1]["output"], str(out))
        self.assertFalse(list(self.base.glob(".stillframe-*")))
        return out

    def test_cut_zoom_caption_camera_and_audio(self):
        path = self.export("edit.mp4", {
            "events": "events.json", "mic": "mic.m4a", "camera": "camera.mov",
            "segments": [{"start": .25, "end": 1.25, "rate": .5},
                         {"start": 1.75, "end": 2.75, "rate": 2}],
            "zooms": [{"start": 0, "end": 1.0, "x": .25, "y": .5, "scale": 2}],
            "captions": [{"start": .45, "end": .8, "text": "Xin chào Việt Nam!\nTốc độ: 0.5×"}],
            "style": {"background": "#ECECEC", "cameraScale": .25,
                      "padding": .1, "cornerRadius": 20, "cursorScale": 2}
        }, "--width", 320, "--height", 180, "--fps", 24)
        meta = info(path)
        self.assertEqual([s["codec_name"] for s in meta["streams"]], ["h264", "aac"])
        self.assertEqual(int(meta["streams"][0]["nb_frames"]), 60)
        self.assertAlmostEqual(float(meta["format"]["duration"]), 2.5, delta=.03)
        at_click = frame(path, .62)
        self.assertGreater(rgb(at_click, 220, 85)[2], 200)  # zoom makes right side blue
        self.assertGreater(min(rgb(at_click, 5, 5)), 195)   # light outside background
        self.assertGreater(min(rgb(at_click, 34, 20)), 80)  # rounded screen corner
        self.assertGreater(min(rgb(at_click, 292, 152)[::2]), 185)  # camera
        self.assertGreater(sum(min(rgb(at_click, x, y)) > 170 for x in range(70,250)
                               for y in range(124,161)), 12)  # white captions
        self.assertGreater(sum(rgb(at_click, x, y)[1] > 85 for x in range(136,186)
                               for y in range(65,115)), 6)  # cursor / ring
        self.assertGreater(rgb(frame(path, 1.8), 220, 85)[1], 210)  # zoom ended
        self.assertGreater(rgb(frame(path, 2.2), 160, 85)[0], 210)  # after cut
        samples = array.array("h", ffmpeg("-ss", "0.3", "-t", "0.7",
                                          "-i", path, "-ac", 1, "-ar", 8000, "-f", "s16le", "pipe:1"))
        self.assertGreater(tone(samples, 440), 500)
        self.assertGreater(tone(samples, 880), 500)
        self.assertLess(tone(samples, 1100), 120)

    def test_disable_overlays_and_mute_source(self):
        path = self.export("plain.mp4", {
            "style": {"showCamera": False, "showCursor": False, "showClicks": False,
                      "systemVolume": 0, "micVolume": 0, "cornerRadius": 0, "padding": 0,
                      "aspect": "source"},
            "camera": "camera.mov", "mic": "mic.m4a", "events": "events.json"
        }, "--width", 320, "--fps", 30)
        streams = info(path)["streams"]
        self.assertEqual(len(streams), 1)
        self.assertEqual(streams[0]["height"], 180)
        self.assertAlmostEqual(float(streams[0]["duration"]), 3, delta=.001)
        pixels = frame(path, .57)
        self.assertGreater(rgb(pixels, 292, 152)[1], 220)
        self.assertTrue(all(rgb(pixels, x, y)[1] < 40 for x in range(65,100) for y in range(75,105)))

    def test_late_mic_keeps_leading_silence(self):
        ffmpeg("-i", self.base/"mic.m4a", "-c:a", "copy", "-output_ts_offset", "0.5",
               self.base/"late.m4a")
        path = self.export("late.mp4", {"mic": "late.m4a", "style": {"systemVolume": 0}},
                           "--width", 320, "--height", 180)
        pcm = array.array("h", ffmpeg("-i", path, "-ac", 1, "-ar", 8000, "-f", "s16le", "pipe:1"))
        self.assertLess(max(abs(v) for v in pcm[:3000]), 100)
        self.assertGreater(tone(pcm[5000:9000], 880), 500)

    def test_vertical_gif(self):
        path = self.export("mobile.gif", {"style": {"aspect": "9:16"},
                           "segments": [{"start": .25, "end": 2.75, "rate": 2}]},
                           "--height", 320, "--fps", 12)
        streams = info(path)["streams"]
        self.assertEqual(len(streams), 1)
        self.assertEqual(streams[0]["codec_name"], "gif")
        self.assertEqual((streams[0]["width"], streams[0]["height"]), (180, 320))
        self.assertEqual(int(streams[0]["nb_frames"]), 15)
        self.assertAlmostEqual(float(streams[0]["duration"]), 1.25, delta=.02)
        ffmpeg("-i", path, "-f", "null", "-")

    def test_bad_edit_does_not_replace_previous_export(self):
        out = self.base/"protected.mp4"
        out.write_bytes(b"keep me")
        for asset, end in (("screen.mov", .1), ("../screen.mov", 1.25)):
            p = self.base/"bad.json"
            p.write_text(json.dumps({"screen": asset, "segments": [{"start": .3, "end": end}]}))
            result = subprocess.run([sys.executable, CLI, "--project", p, "--output", out],
                                    capture_output=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(out.read_bytes(), b"keep me")

    def test_zoom_composition_edges_and_cuts(self):
        motion = Motion([Cut(0, 1, 1, 0), Cut(2.5, 3.5, .5, 1)],
                        [Zoom(.1, 2.9, .1, .85, 2), Zoom(.2, 3.3, .7, .2, 3)], 30)
        for t in (.5, 1):
            x, y = motion.project((.1, .85), t, 100, 100)
            self.assertAlmostEqual(x, 20)
            self.assertAlmostEqual(y, 70)
        self.assertEqual(motion.project((.5, .5), 2.9, 100, 100), (50, 50))


if __name__ == "__main__":
    unittest.main(verbosity=2)
