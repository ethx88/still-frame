"""Measure actual video and audio events through capture-style assets and export."""
from array import array
from fractions import Fraction
from itertools import groupby
from pathlib import Path
import json
import math
import sys
import tempfile
import unittest

from test_render import CLI, binary, ffmpeg, info, run

W, H = 320, 180
SOURCE_EVENTS = (0.8, 3.0, 4.8, 7.6)
EDITED_EVENTS = (0.8, 2.4, 4.2)
DELAYS = (0.2, 0.1, 0.4)
STEP = 480  # 10 ms at 48 kHz


def gate(clock, starts, length=.15):
    return '+'.join(f'between({clock},{t:.3f},{t + length:.3f})' for t in starts)


def flash(starts, color, width, height):
    return (f"color=c=black:s={width}x{height}:r=60:d=8,"
            f"drawbox=c={color}:t=fill:enable='{gate('t', starts)}'")


def bursts(starts, hz):
    return f"aevalsrc='0.2*sin(2*PI*{hz}*t)*({gate('t', starts)})':s=48000:d=8"


def decoded_clock(path, stream):
    meta = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams", stream,
                          "-show_frames", "-show_streams", "-show_entries",
                          "stream=time_base:frame=best_effort_timestamp,nb_samples", "-of", "json", path))
    unit = Fraction(meta["streams"][0]["time_base"])
    return [(int(frame["best_effort_timestamp"]) * unit, int(frame.get("nb_samples", 0)))
            for frame in meta["frames"]]


def onsets(times, flags):
    return [float(next(group)[0]) for present, group in
            groupby(zip(times, flags), lambda row: row[1]) if present]


def pixel_events(path, width, height, probes):
    raw = ffmpeg("-i", path, "-an", "-fps_mode", "passthrough", "-f", "rawvideo",
                 "-pix_fmt", "rgb24", "-threads", "1", "pipe:1")
    times = [t for t, _ in decoded_clock(path, "v:0")]
    assert len(times) * width * height * 3 == len(raw)
    events = []
    for x, y, channel in probes:
        values = [raw[i+(y*width+x)*3 : i+(y*width+x)*3+3]
                  for i in range(0, len(raw), width*height*3)]
        events.append(onsets(times, [p[channel] > 175 and all(v < 85 for c, v in enumerate(p)
                                                              if c != channel) for p in values]))
    return events


def tone_events(path, frequencies):
    frames = decoded_clock(path, "a:0")
    assert all(a + Fraction(n, 48000) == b for (a, n), (b, _) in zip(frames, frames[1:])), frames[:4]
    pcm = array("f", ffmpeg("-i", path, "-vn", "-ac", 1, "-ar", 48000, "-f", "f32le", "pipe:1"))
    if sys.byteorder != "little":
        pcm.byteswap()
    assert len(pcm) == sum(n for _, n in frames)
    first = frames[0][0]  # decoder presentation timestamp, not packet PTS before AAC priming
    result = []
    for hz in frequencies:
        angles = [2*math.pi*hz*i/48000 for i in range(STEP)]
        cs, sn = [math.cos(a) for a in angles], [math.sin(a) for a in angles]
        levels = []
        for i in range(0, len(pcm)-STEP+1, STEP):
            block = pcm[i:i+STEP]
            levels.append(2*math.hypot(sum(x*y for x, y in zip(block, cs)),
                                       sum(x*y for x, y in zip(block, sn)))/STEP)
        result.append(onsets((first+Fraction(i*STEP, 48000) for i in range(len(levels))),
                             [level > .05 for level in levels]))
    return result


class ContentSync(unittest.TestCase):
    def test_screen_system_camera_mic_through_cut_and_retime(self):
        with tempfile.TemporaryDirectory(prefix="stillframe-av-sync-") as dirname:
            work = Path(dirname)
            screen, cam, mic = [work/n for n in ("screen.mov", "camera.mov", "mic.wav")]
            delayed = tuple(t+.2 for t in SOURCE_EVENTS)
            ffmpeg("-f", "lavfi", "-i", flash(SOURCE_EVENTS, "red", W, H),
                   "-f", "lavfi", "-i", bursts(SOURCE_EVENTS, 997),
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", screen)
            ffmpeg("-f", "lavfi", "-i", flash(delayed, "lime", 160, 90),
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", cam)
            ffmpeg("-f", "lavfi", "-i", bursts(delayed, 1703), "-c:a", "pcm_s16le", mic)
            # Positive controls in the source, including the event removed by the edit.
            self.events_close(pixel_events(screen, W, H, [(20, 20, 0)])[0], SOURCE_EVENTS, .017)
            self.events_close(tone_events(screen, [997])[0], SOURCE_EVENTS, .011)
            self.events_close(pixel_events(cam, 160, 90, [(20, 20, 1)])[0], delayed, .017)
            self.events_close(tone_events(mic, [1703])[0], delayed, .011)
            self.check_exports(work, screen, cam, mic, "zero")
            # Simulate independent device tracks starting after screen capture.
            # Keep the same flash/tone times on the recording clock, despite
            # deliberately shifting each track's media start by a different amount.
            late_cam, late_mic = work/"late-camera.mov", work/"late-mic.mov"
            ffmpeg("-f", "lavfi", "-itsoffset", "0.25", "-i",
                   flash([t-.25 for t in delayed], "lime", 160, 90),
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", late_cam)
            ffmpeg("-f", "lavfi", "-itsoffset", "0.125", "-i",
                   bursts([t-.125 for t in delayed], 1703), "-c:a", "pcm_s16le", late_mic)
            self.assertEqual(decoded_clock(late_cam, "v:0")[0][0], Fraction(1, 4))
            self.assertEqual(decoded_clock(late_mic, "a:0")[0][0], Fraction(1, 8))
            self.events_close(pixel_events(late_cam, 160, 90, [(20, 20, 1)])[0], delayed, .017)
            self.events_close(tone_events(late_mic, [1703])[0], delayed, .011)
            self.check_exports(work, screen, late_cam, late_mic, "late")

    def check_exports(self, work, screen, cam, mic, label):
        project = work/"project.json"
        project.write_text(json.dumps({
            "screen": screen.name, "camera": cam.name, "mic": mic.name, "duration": 8,
            "segments": [{"start": a, "end": b, "rate": r}
                         for a, b, r in [(0, 2, 1), (4, 6, 2), (7, 8, .5)]],
            "style": {"padding": 0, "cornerRadius": 0, "shadow": False, "showCursor": False,
                      "showClicks": False, "cameraShape": "square"}
        }))
        people = [t+d for t, d in zip(EDITED_EVENTS, DELAYS)]
        for fps in (30, 60):
            with self.subTest(track_starts=label, fps=fps):
                out = work/f"edit-{label}-{fps}.mp4"
                run(sys.executable, "-B", CLI, "--project", project, "--output", out,
                    "--width", W, "--height", H, "--fps", fps)
                self.assertEqual([s["codec_name"] for s in info(out)["streams"]], ["h264", "aac"])
                vs, vc = pixel_events(out, W, H, [(20, 20, 0), (295, 155, 1)])
                a_sys, a_mic = tone_events(out, [997, 1703])
                print(f"Content sync ({label}, {fps} fps, seconds): "
                      f"screen {vs}; camera {vc}; system {a_sys}; mic {a_mic}", flush=True)
                # Video may quantize to one output frame. Tone blocks are 10 ms,
                # allowing a further 25 ms for atempo's pitch-preserving overlap.
                for observed, expected in [(vs, EDITED_EVENTS), (vc, people)]:
                    self.events_close(observed, expected, 1/fps+.001)
                for observed, expected in [(a_sys, EDITED_EVENTS), (a_mic, people)]:
                    self.events_close(observed, expected, .035)
                for a, v in [(a_sys, vs), (a_mic, vc)]:
                    self.events_close(a, v, .035+1/fps)
                for first, second in [(vs, vc), (a_sys, a_mic)]:
                    self.events_close([b-a for a, b in zip(first, second)], DELAYS, .04)

    def events_close(self, actual, expected, delta):
        self.assertEqual(len(actual), len(expected), (actual, expected))
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want, delta=delta, msg=(actual, expected))


if __name__ == "__main__":
    unittest.main()
