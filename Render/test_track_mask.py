"""Local, synthetic end-to-end tracker tests; no screen or camera access."""
import bisect
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
from render import binary

try:
    import cv2
    import numpy as np
except (ImportError, OSError):
    cv2 = np = None

CLI = Path(__file__).with_name("track_mask.py")
W, H = 320, 180
TW, TH = 76, 28


def location(frame):
    # Scroll a page up, then drag a floating card to the right.
    return 24 + 4*max(0, frame-30), 104 - 2*min(frame, 30)


def make_fixture(directory, scenario="clean", scale=1):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    bg = np.full((H, W, 3), (42, 32, 24), dtype=np.uint8)
    cv2.rectangle(bg, (10, 10), (309, 169), (66, 49, 39), -1)
    cv2.putText(bg, "INBOX  /  SAMPLE", (25, 30), cv2.FONT_HERSHEY_SIMPLEX,
                .4, (225, 225, 225), 1, cv2.LINE_AA)
    for y in range(44, 159, 18):
        cv2.line(bg, (24, y), (290, y), (85, 72, 63), 2)
    card = np.full((TH, TW, 3), (55, 211, 253), dtype=np.uint8)
    cv2.rectangle(card, (4, 4), (9, 23), (120, 25, 45), -1)
    cv2.putText(card, "A7-192", (13, 19), cv2.FONT_HERSHEY_SIMPLEX,
                .46, (20, 22, 28), 1, cv2.LINE_AA)
    if scenario == "flat":
        card[:] = 130
    cmd = [binary("ffmpeg"), "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo",
           "-pix_fmt", "bgr24", "-s", f"{W*scale}x{H*scale}", "-framerate", "30",
           "-i", "pipe:0", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15",
           "-pix_fmt", "yuv420p", "-threads", "2", str(root/"screen.mov")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(60):
            pic = bg.copy()
            x, y = location(i)
            if scenario != "gaps" or not 10 <= i < 18:
                pic[y:y+TH, x:x+TW] = card
            if scenario == "duplicate" or (scenario == "gaps" and 32 <= i < 40):
                pic[120:120+TH, 210:210+TW] = card
            if scenario == "gaps" and 46 <= i < 51:
                pic[y:y+TH, x+20:x+51] = 25
            if scale != 1:
                pic = cv2.resize(pic, (W*scale, H*scale), interpolation=cv2.INTER_LINEAR)
            proc.stdin.write(pic.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=30):
            raise RuntimeError("Could not encode tracker test scene.")
    x, y = location(24)
    mask = dict(start=0, end=2, x=x/W, y=y/H, width=TW/W, height=TH/H)
    (root/"mask.json").write_text(json.dumps(dict(mask, anchor=.8)), encoding="utf-8")
    project = {"duration": 2, "screen": "screen.mov", "segments": [{"start": 0, "end": 2, "rate": 1}],
               "style": {"padding": 0, "cornerRadius": 0, "aspect": "source"},
               "masks": [dict(mask, kind="solid", color="#111827", strength=1)]}
    (root/"project.json").write_text(json.dumps(project), encoding="utf-8")
    return mask


def position(result, t):
    if any(gap["start"] <= t < gap["end"] for gap in result["lost"]):
        return None
    keys = result["keyframes"]
    i = bisect.bisect_right([k["t"] for k in keys], t) - 1
    if i < 0:
        return None
    a, b = keys[i], keys[min(i+1, len(keys)-1)]
    fraction = (t-a["t"])/(b["t"]-a["t"]) if b["t"] > a["t"] else 0
    return tuple((a[k] + (b[k]-a[k])*fraction)*length for k, length in (("x", W), ("y", H)))


@unittest.skipUnless(cv2 is not None, "Optional tracker: install opencv-python-headless and numpy")
class Tracker(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Stillframe mask thử ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root/"motion.json"
        exe=os.environ.get("STILLFRAME_TEST_SWIFT_TRACKER")
        self.cmd = ([exe] if exe else [sys.executable, "-B", str(CLI)]) + ["--source", str(self.root/"screen.mov"),
                    "--mask", str(self.root/"mask.json"), "--output", str(self.output)]

    def track(self, scenario, **options):
        make_fixture(self.root, scenario, **options)
        result = subprocess.run(self.cmd, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertFalse(result.stdout, "The helper must not print source content.")
        data = json.loads(self.output.read_text())
        self.assertEqual(set(data), {"keyframes", "lost"})
        self.assertLessEqual(len(data["keyframes"]), 6000)
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {"motion.json", "screen.mov", "project.json", "mask.json"})
        return data

    def test_midpoint_reference_in_both_directions(self):
        result = self.track("clean")
        self.assertFalse(result["lost"])
        for n in range(120):
            x, y = position(result, n/60)
            a, b = location(n//2)
            self.assertLess(math.hypot(x-a, y-b), 1.2, n)

    def test_scaled_source(self):
        result = self.track("clean", scale=4)
        self.assertFalse(result["lost"])
        for n in (0, 24, 51, 58):
            x, y = position(result, n/30)
            a, b = location(n)
            self.assertLess(math.hypot(x-a, y-b)*4, 3.1)

    def test_occluded_duplicate_and_partly_covered_are_lost(self):
        result = self.track("gaps")
        for start, end in [(10, 18), (32, 40), (46, 51)]:
            for n in range(start*2, end*2):
                self.assertIsNone(position(result, n/60), n)
        for n in (3, 23, 42, 56):
            x, y = position(result, n/30)
            a, b = location(n)
            self.assertLess(math.hypot(x-a, y-b), 1.2)

    def test_duplicate_or_flat_reference_is_entirely_lost(self):
        for kind in ("duplicate", "flat"):
            with self.subTest(kind=kind):
                result = self.track(kind)
                self.assertEqual(result["lost"], [{"start": 0, "end": 2}])

    def test_invalid_mask_never_replaces_an_existing_result(self):
        mask = make_fixture(self.root)
        self.output.write_text("previous")
        for change in ({"start": -.1}, {"end": 101}, {"anchor": 5}, {"width": 1.5}, {"x": True}):
            (self.root/"mask.json").write_text(json.dumps({**mask, **change}))
            result = subprocess.run(self.cmd, capture_output=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.output.read_text(), "previous")


if __name__ == "__main__":
    unittest.main(verbosity=2)
