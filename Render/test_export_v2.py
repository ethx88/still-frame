#!/usr/bin/env python3
"""Exercise the real MP4/GIF CLI, including explicit HEVC failures."""
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from render import binary, mp4_options

CLI = Path(__file__).with_name("render.py").resolve()


def run(*cmd, env=None, success=True):
    response = sp.run(list(map(str, cmd)), capture_output=True, timeout=90, env=env)
    if success and response.returncode:
        raise AssertionError(response.stderr.decode(errors="replace"))
    return response


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="Stillframe codecs ")
        cls.root = Path(cls.folder.name)
        cls.project = cls.root / "project.json"
        cls.ffmpeg = binary("ffmpeg")
        encoders = run(cls.ffmpeg, "-hide_banner", "-encoders").stdout
        cls.has_hevc = bool(re.search(rb"\s+libx265\s+", encoders))
        run(cls.ffmpeg, "-nostdin", "-loglevel", "error", "-f", "lavfi",
            "-i", "testsrc2=size=240x136:rate=12:duration=1", "-f", "lavfi",
            "-i", "sine=frequency=550:sample_rate=48000:duration=1",
            "-c:v", "libx264", "-c:a", "aac", cls.root / "source.mov")
        cls.project.write_text(json.dumps({"screen": "source.mov", "duration": 1,
                                          "style": {"aspect": "source"}}))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def export(self, name, *flags):
        path = self.root / name
        result = run(sys.executable, CLI, "--project", self.project, "--output", path,
                     "--width", 240, "--height", 136, "--fps", 12, "--progress", *flags)
        summary = json.loads(result.stdout.splitlines()[-1])
        streams = json.loads(run(binary("ffprobe"), "-v", "error", "-show_streams",
                                 "-of", "json", path).stdout)["streams"]
        run(self.ffmpeg, "-v", "error", "-xerror", "-i", path, "-f", "null", "-")
        self.assertEqual(summary["codec"], streams[0]["codec_name"])
        self.assertEqual(int(streams[0]["nb_frames"]), 12)
        self.assertEqual(summary["output"], str(path))
        return summary, streams

    def check_profiles(self, codec, tag):
        factors, presets = [], set()
        for level in ("draft", "balanced", "high"):
            with self.subTest(codec=codec, quality=level):
                flags = mp4_options(self.ffmpeg, level, codec)
                factors.append(int(flags[flags.index("-crf") + 1]))
                presets.add(flags[flags.index("-preset") + 1])
                # No flags for the old default; older callers retain balanced H.264.
                params = [] if (level, codec) == ("balanced", "h264") else [
                    "--codec", codec, "--quality", level]
                summary, streams = self.export(f"{codec}-{level}.mp4", *params)
                self.assertEqual(summary["quality"], level)
                self.assertEqual([s["codec_name"] for s in streams], [codec, "aac"])
                self.assertEqual(streams[0]["codec_tag_string"], tag)
                self.assertEqual(streams[0]["pix_fmt"], "yuv420p")
                self.assertAlmostEqual(float(streams[0]["duration"]), 1, delta=.01)
        self.assertEqual(len(presets), 3)
        self.assertTrue(factors[0] > factors[1] > factors[2])

    def test_h264_profiles_and_legacy_default(self):
        self.check_profiles("h264", "avc1")

    def test_hevc_profiles_are_tagged_hvc1(self):
        if not self.has_hevc:
            self.skipTest("Optional FFmpeg encoder libx265 not installed")
        self.check_profiles("hevc", "hvc1")

    def test_gif_keeps_palette_and_no_audio(self):
        summary, streams = self.export("loop.gif", "--codec", "hevc", "--quality", "high")
        self.assertIsNone(summary["quality"])
        self.assertEqual([s["codec_name"] for s in streams], ["gif"])

    def test_invalid_option_preserves_previous_file(self):
        output = self.root / "prior.mp4"
        output.write_bytes(b"original")
        for key, value in (("--codec", "vp9"), ("--quality", "medium")):
            result = run(sys.executable, CLI, "--project", self.project, "--output", output,
                         key, value, success=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn(key.encode(), result.stderr)
            self.assertEqual(output.read_bytes(), b"original")

    def test_missing_hevc_never_substitutes_h264(self):
        # A minimal encoder-list fixture to simulate a Mac with no libx265.
        ffmpeg = self.root / "only-h264"
        ffmpeg.write_text("#!/bin/sh\necho ' V....D libx264 mock H264 encoder'\n")
        ffmpeg.chmod(0o700)
        output = self.root / "previous.mp4"
        output.write_bytes(b"original")
        result = run(sys.executable, CLI, "--project", self.project, "--output", output,
                     "--codec", "hevc", "--width", 240, "--height", 136, success=False,
                     env=dict(os.environ, STILLFRAME_FFMPEG=str(ffmpeg)))
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"libx265", result.stderr)
        self.assertEqual(output.read_bytes(), b"original")
        self.assertFalse(list(self.root.glob(".stillframe-*")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
