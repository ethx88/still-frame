"""Read-only capture diagnostic regressions using labeled local media."""

from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/check-capture-motion.py"
spec = importlib.util.spec_from_file_location("capture_motion", CLI)
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def pts(values):
    return (f"pts={i}\n" for i in values)


def sha(p):
    digest = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


class Cadence(unittest.TestCase):
    def test_exact_rate_and_range_end(self):
        m = capture.cadence(pts(range(20, 25)), F(1, 60), 60, F(1, 60), F(4, 60), None)
        w = m["measuredWindow"]
        self.assertEqual((3, 2, 0, 16.666667), (w["samples"], w["intervals"], w["longIntervals"], w["meanIntervalMs"]))
        self.assertEqual(0.05, w["lastIncludedScreenSeconds"])

    def test_no_early_window_interval_and_strict_threshold(self):
        # Clock 1/120: exactly three ticks equal 1.5x60-fps and do not count.
        m = capture.cadence(pts([10, 12, 15, 19, 22]), F(1, 120), 60, F(1, 60), F(1, 10), None)
        w = m["measuredWindow"]
        self.assertEqual((3, 2, 1), (w["samples"], w["intervals"], w["longIntervals"]))
        self.assertEqual(33.333333, w["worstIntervalMs"])
        self.assertEqual(0.041667, w["worstStartsAtScreenSeconds"])

    def test_static_not_added_to_measured_window_and_too_few(self):
        m = capture.cadence(pts([0, 1, 2, 4, 12, 18]), F(1, 60), 60, F(0), F(1, 15), (F(1, 10), F(2, 5)))
        self.assertEqual(0, m["measuredWindow"]["longIntervals"])
        self.assertEqual(1, m["operatorLabeledStaticReference"]["longIntervals"])
        for count, window in [(1, (F(1, 15), F(1, 12))), (0, (F(10), None))]:
            w = capture.cadence(pts([0, 1, 2, 4]), F(1, 60), 60, *window, None)["measuredWindow"]
            self.assertEqual((count, "too_few_samples", None, None),
                             (w["samples"], w["windowState"], w["meanIntervalMs"], w["worstIntervalMs"]))

    def test_reject_bad_packet_orders_and_missing_pts(self):
        for bad in ([], ["pts=N/A"], ["other=0"], ["pts=2", "pts=2"], ["pts=2", "pts=1"]):
            with self.subTest(lines=bad):
                with self.assertRaises(capture.DiagnosticError):
                    capture.cadence(bad, F(1, 60), 60, F(0), None, None)
        w = capture.cadence(["pts=-10|something=2", "pts=-9"], F(1, 30), 30, F(0), None, None)
        self.assertEqual(33.333333, w["measuredWindow"]["worstIntervalMs"])

    def test_source_window_rejects_nonzero_first_packet(self):
        with self.assertRaisesRegex(capture.DiagnosticError, "Source clock"):
            capture.cadence(pts([60,61,62]), F(1,60), 60, F(0), F(1), None, True)
        self.assertEqual(3, capture.cadence(pts([0,1,2]), F(1,60), 60, F(0), F(1), None, True)["measuredWindow"]["samples"])

    def test_audio_summary_does_not_invent_missing_clocks(self):
        a = {"codec_type": "audio", "time_base": "1/48000", "start_pts": 480, "duration_ts": 1000}
        self.assertEqual(10, capture.audio_summary([a], F(0))["containerStartOffsetFromScreenMs"])
        self.assertNotIn("containerStartOffsetFromScreenMs", capture.audio_summary([a], None))
        self.assertEqual({"state": "absent"}, capture.audio_summary([], F(0)))
        self.assertEqual({"state": "ambiguous"}, capture.audio_summary([a, a], F(0)))
        self.assertEqual({"state": "present"}, capture.audio_summary([{"codec_type": "audio"}], F(0)))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "local FFmpeg tools required")
class Media(unittest.TestCase):
    def cli(self, folder, *rest):
        return sp.run([sys.executable, "-B", CLI, folder, "--fps", "60", *rest], capture_output=True, text=True, timeout=20)

    def ff(self, *args):
        return sp.check_output(["ffmpeg", "-nostdin", "-v", "error", *args], timeout=20)

    def test_exact_source_motion_static_audio_and_no_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            screen = out / "screen.mov"
            # Real VFR frame omissions within a moving 60-fps source; the
            # separately declared static interval has a held frame every 250ms.
            self.ff("-f", "lavfi", "-i", "testsrc2=s=256x144:r=60:d=4",
                    "-f", "lavfi", "-i", "sine=f=703:r=48000:d=4",
                    "-vf", "select='not(between(n,120,122))*if(gte(n,180),not(mod(n,15)),1)'",
                    "-filter_threads", "1", "-fps_mode", "passthrough", "-enc_time_base", "1/6000",
                    "-video_track_timescale", "6000", "-bsf:v", "setts=duration=100",
                    "-c:v", "libx264", "-preset", "ultrafast", "-bf", "0", "-threads", "1", "-c:a", "aac", screen)
            mic = out / "mic.m4a"
            self.ff("-f", "lavfi", "-i", "sine=f=907:r=48000:d=3.75", "-c:a", "aac", mic)
            events = out / "events.json"
            events.write_text("not even valid JSON; the cadence tool must never open this sidecar")
            backups = {f.name: sha(f) for f in out.iterdir()}
            pcm = lambda f: self.ff("-i", f, "-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "s16le", "-")
            before = [hashlib.sha256(pcm(f)).hexdigest() for f in (screen, mic)]
            p = self.cli(out, "--start", "0", "--end", "3", "--static", "3", "4")
            self.assertEqual(0, p.returncode, p.stderr)
            data = json.loads(p.stdout)
            w = data["measuredWindow"]
            s = data["operatorLabeledStaticReference"]
            self.assertEqual((177, 176, 1), (w["samples"], w["intervals"], w["longIntervals"]))
            self.assertEqual(66.666667, w["worstIntervalMs"])
            self.assertEqual(1.983333, w["worstStartsAtScreenSeconds"])
            self.assertEqual(round(float(F(179000, 60*176)), 6), w["meanIntervalMs"])
            self.assertEqual((4, 3, 3, 250), (s["samples"], s["intervals"], s["longIntervals"], s["worstIntervalMs"]))
            for key in ("systemAudio", "micAudio"):
                self.assertEqual(48000, data[key]["sampleRate"])
                self.assertEqual("present", data[key]["state"])
                self.assertEqual(0, data[key]["containerStartOffsetFromScreenMs"])
            self.assertEqual(before, [hashlib.sha256(pcm(f)).hexdigest() for f in (screen, mic)])
            self.assertEqual(backups, {f.name: sha(f) for f in out.iterdir()})
            mic.write_bytes(b"invalid optional audio")
            more = self.cli(out, "--end", "3")
            self.assertEqual(0, more.returncode, more.stderr)
            self.assertEqual({"state": "unreadable"}, json.loads(more.stdout)["micAudio"])

    def test_refuse_reordered_external_or_incomplete_and_bad_window(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            screen = out / "screen.mov"
            bad = self.cli(out)
            self.assertEqual(2, bad.returncode)
            self.assertNotIn(str(out), bad.stderr)
            screen.symlink_to(out / "different.mov")
            bad = self.cli(out)
            self.assertEqual(2, bad.returncode)
            self.assertIn("regular file", bad.stderr)
            screen.unlink()
            screen.write_bytes(b"partial media")
            bad = self.cli(out)
            self.assertEqual(2, bad.returncode)
            self.assertNotIn(str(out), bad.stderr)
            screen.unlink()
            bad = self.cli(out, "--end", "3", "--static", "2", "4")
            self.assertEqual(2, bad.returncode)
            self.assertIn("disjoint", bad.stderr)
            self.ff("-f", "lavfi", "-i", "testsrc2=s=256x144:r=60:d=1",
                    "-c:v", "libx264", "-preset", "veryfast", "-bf", "2", "-threads", "1", screen)
            bad = self.cli(out)
            self.assertEqual(2, bad.returncode)
            self.assertIn("frame reordering", bad.stderr)


if __name__ == "__main__":
    unittest.main()
