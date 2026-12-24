"""Decode actual frame IDs, including VFR with a misleadingly perfect average."""
from bisect import bisect_right
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_render import CLI, binary, run, ffmpeg
from render import Graph, edits
from visuals import Mask, apply, validate_style

W, H = 128, 72
STYLE = dict(padding=0, cornerRadius=0, shadow=False, showCursor=False, showClicks=False)


def fixture(path, rate="60", irregular=False):
    # The last sample has the same PTS/duration as CFR. Move intervening
    # timestamps by more than half a 60 Hz tick, both earlier and later.
    extra = []
    if irregular:
        extra = ["-vf", "settb=1/6000,setpts='N*100+if(eq(mod(N,6),1),61,if(eq(mod(N,6),4),-55,0))'",
                 "-fps_mode", "passthrough", "-enc_time_base", "1/6000", "-video_track_timescale", "6000",
                 "-bsf:v", "setts=duration=100"]
    frames = bytearray()
    # Asymmetric, spatially varying chroma including Warm’s clamp points.
    u = (bytes([19])*16 + bytes([152])*32 + bytes([208])*16) * (H//2)
    v = (bytes([236])*16 + bytes([104])*32 + bytes([166])*16) * (H//2)
    for n in range(96):
        row = b"".join(bytes([230 if n & (1 << b) else 24])*16 for b in range(8))
        frames.extend(row * H + u + v)
    subprocess.run([binary("ffmpeg"), "-v", "error", "-nostdin", "-f", "rawvideo", "-pix_fmt", "yuv420p",
                    "-s", f"{W}x{H}", "-framerate", rate, "-i", "-", *extra, "-threads", "1",
                    "-c:v", "libx264", "-bf", "0", "-pix_fmt", "yuv420p", path],
                   input=frames, check=True, timeout=20)


def decode(path):
    doc = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "frame=best_effort_timestamp:stream=avg_frame_rate,time_base", "-of", "json", path))
    stream, = doc["streams"]
    pts = [Fraction(stream["time_base"])*f["best_effort_timestamp"] for f in doc["frames"]]
    pixels = ffmpeg("-i", path, "-pix_fmt", "gray", "-fps_mode", "passthrough", "-threads", "1",
                    "-f", "rawvideo", "-")
    assert len(pixels) == len(pts)*W*H
    ids = [sum(1 << b for b in range(8) if pixels[(i*H+H//2)*W+b*16+8] > 125) for i in range(len(pts))]
    return pts, ids, Fraction(stream["avg_frame_rate"])


def render(base, source, spans, fps, preview, effect=None):
    project, output = base/"edits.json", base/"output.mp4"
    segments = [dict(start=a/60, end=b/60, rate=1) for a, b in spans]
    style = STYLE if effect is None else dict(STYLE, effect=effect)
    project.write_text(json.dumps(dict(screen=source.name, duration=1.6, style=style, segments=segments)))
    run(sys.executable, "-B", CLI, "--project", project, "--output", output,
        "--width", W, "--height", H, "--fps", fps,
        *(["--preview-job", "--quality", "draft"] if preview else []))
    return decode(output)


def render_single(base, source, start, end, fps, preview, rate=1, duration=1.6):
    project, output = base/"single.json", base/"single.mp4"
    project.write_text(json.dumps(dict(screen=source.name, duration=duration, style=STYLE,
                                       segments=[dict(start=start, end=end, rate=rate)])))
    run(sys.executable, "-B", CLI, "--project", project, "--output", output,
        "--width", W, "--height", H, "--fps", fps,
        *(["--preview-job", "--quality", "draft"] if preview else []))
    return decode(output)


class DraftGrid(unittest.TestCase):
    def test_single_trim_ingress_keeps_its_covering_frame(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base/"screen.mov"
            fixture(source)
            cases = [
                (.45, .95, 60, True, 1, range(27, 57)),
                (.45, .95, 60, False, 1, range(27, 57)),
                (.50, .95, 60, True, 1, range(30, 57)),
                (.450001, .95, 60, True, 1, range(27, 57)),
                (.20, .45, 60, True, 1, range(12, 27)),
                (.45, .95, 30, True, .5, range(27, 57)),
                (.45, .95, 60, True, .5, [i for i in range(27, 57) for _ in range(2)]),
            ]
            for start, end, fps, preview, rate, want in cases:
                with self.subTest(start=start, end=end, fps=fps, preview=preview, rate=rate):
                    pts, ids, actual_fps = render_single(base, source, start, end, fps, preview, rate)
                    self.assertEqual(pts, [Fraction(i, fps) for i in range(len(want))])
                    self.assertEqual(actual_fps, fps)
                    self.assertEqual(ids, list(want))

    def test_single_trim_with_late_screen_track_uses_source_clock(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source, delayed = base/"screen.mov", base/"delayed.mov"
            fixture(source)
            run(binary("ffmpeg"), "-v", "error", "-nostdin", "-itsoffset", "0.2", "-i", source,
                "-f", "lavfi", "-i", "sine=frequency=781:sample_rate=48000:duration=1.82",
                "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", delayed)
            pts, ids, actual_fps = render_single(base, delayed, .45, .95, 60, True, duration=1.82)
            self.assertEqual(actual_fps, 60)
            self.assertEqual(pts, [Fraction(i, 60) for i in range(30)])
            self.assertEqual(ids, list(range(15, 45)))

    def test_single_ingress_guard_does_not_advance_mask_or_camera_paths(self):
        cuts = edits(dict(segments=[dict(start=.45, end=.95, rate=1)]), 1.6)[0]
        solid = Mask(.45, .8, "solid", "#000000", 1, .15, .2, .4, .4)
        plain = Graph(Path("."), 60, cuts)
        plain.video("0", "screen", {"width": W, "height": H})
        cam = Graph(Path("."), 60, cuts)
        cam.video("0", "cam", {"width": W, "height": H})
        masked = Graph(Path("."), 60, cuts)
        masked.masks = [solid]
        masked.video("0", "screen", {"width": W, "height": H})
        self.assertIn("if(lt(pts,450000),0,if(lt(t,0.95),1,0))", plain.lines[-1])
        for graph in cam, masked:
            self.assertIn("if(lt(t,0.45),0,if(lt(t,0.95),1,0))", graph.lines[-1])
        self.assertIn("drawbox", masked.lines[-1])
        for graph in plain, cam, masked:
            self.assertIn("setpts='((0+max(0,T-0.45)/1))/TB'", graph.lines[-1])

    def test_first_multi_cut_static_solid_uses_integer_ingress_only(self):
        cuts = edits(dict(segments=[dict(start=.2, end=.7, rate=1),
                                    dict(start=1.0, end=1.25, rate=1)]), 1.6)[0]
        solid = Mask(.2, .26, "solid", "#000000", 1, .18, .05, .5, .2)
        blur = Mask(.2, .26, "blur", "#000000", 1, .18, .05, .5, .2)
        lines = {}
        for name, effect, label in (("solid", solid, "screen"),
                                    ("blur", blur, "screen"),
                                    ("camera", solid, "cam")):
            graph = Graph(Path("."), 60, cuts)
            graph.masks = [effect]
            graph.video("0", label, {"width": W, "height": H})
            lines[name] = graph.lines[-1]
        self.assertIn("if(lt(pts,200000),0,", lines["solid"])
        for edge in ("0.7", "1", "1.25"):
            self.assertIn("lt(t," + edge + ")", lines["solid"])
        self.assertIn("drawbox", lines["solid"])
        self.assertEqual(lines["solid"].rsplit("setpts=", 2)[1],
                         lines["blur"].rsplit("setpts=", 2)[1])
        for name in ("blur", "camera"):
            self.assertIn("lt(t,0.2)", lines[name])
            self.assertNotIn("lt(pts,200000)", lines[name])

    def test_first_multi_cut_static_solid_admits_exact_picture_and_keeps_cover(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base/"screen.mov"
            fixture(source)
            intervals = [dict(start=.2, end=.7, rate=1),
                         dict(start=1.0, end=1.25, rate=1)]
            solid = dict(start=.2, end=.26, kind="solid", color="#000000",
                         x=.18, y=.05, width=.5, height=.2, strength=1)
            want = list(range(12, 42)) + list(range(60, 75))
            for masked in (False, True):
                project, out = base/"trim.json", base/"actual.mp4"
                project.write_text(json.dumps(dict(screen=source.name, duration=1.6,
                                                   style=STYLE, segments=intervals,
                                                   masks=[solid] if masked else [])))
                run(sys.executable, "-B", CLI, "--project", project, "--output", out,
                    "--width", W, "--height", H, "--fps", 60)
                pts, ids, actual_fps = decode(out)
                self.assertEqual(pts, [Fraction(i, 60) for i in range(len(want))])
                self.assertEqual(actual_fps, 60)
                self.assertEqual(ids, want)
                # Independent interior crop, above and disjoint from
                # the source ID stripe sampled by decode().
                crop = ffmpeg("-i", out, "-vf", "crop=30:6:36:8", "-pix_fmt", "gray",
                              "-fps_mode", "passthrough", "-threads", "1", "-f", "rawvideo", "-")
                pixels = 30*6
                self.assertEqual(len(crop), len(want)*pixels)
                if masked:
                    self.assertLessEqual(max(crop[:4*pixels]), 3)
                    self.assertGreater(max(crop[6*pixels:8*pixels]), 125)
                else:
                    self.assertGreater(max(crop[:4*pixels]), 125)

    def test_screen_clock_gate(self):
        def clock(end=.4, rate=1, plain=True, label="screen", seek=0):
            segments = [dict(start=0, end=end, rate=rate), dict(start=.8, end=1.6)]
            graph = Graph(Path("."), 30, edits(dict(segments=segments), 1.6)[0])
            graph.plain_grid = plain
            graph.seek_seconds = seek
            graph.video("0", label, {})
            return "settb=1/60,fps=30" in graph.lines[-1]

        self.assertTrue(clock())
        for options in [dict(end=.45), dict(end=.401), dict(end=.40000001), dict(end=.8),
                        dict(rate=2), dict(plain=False), dict(label="cam"), dict(seek=1)]:
            with self.subTest(options=options):
                self.assertFalse(clock(**options))

    def test_unit_cuts_match_the_even_export_ticks(self):
        for rate, irregular in (("60", False), ("30", False), ("60000/1001", False), ("60", True)):
            with self.subTest(rate=rate, irregular=irregular), tempfile.TemporaryDirectory() as td:
                base = Path(td)
                source = base/"screen.mov"
                fixture(source, rate, irregular)
                pts, ids, avg = decode(source)
                self.assertEqual(ids, list(range(96)))
                if irregular:
                    self.assertEqual(avg, 60)
                    self.assertGreater(len(set(b-a for a, b in zip(pts, pts[1:]))), 2)
                # Independently quantize decoded PTS to the standard screen
                # timeline, rounding half ticks up and keeping the last tie.
                ticks = [int(t*60 + Fraction(1, 2)) for t in pts]
                spans = [(6, 18), (30, 60), (66, 96)]
                want = [ids[bisect_right(ticks, t)-1] for start, end in spans for t in range(start, end)]
                for effect in (None, "none", "mono", "warm"):
                    # Natural manual 30 fps must match the same even ticks
                    # as a Draft. The existing grade-only preview scope stays.
                    profiles = [(60, False), (30, True)]
                    if effect in (None, "none"):
                        profiles.append((30, False))
                    for fps, preview in profiles:
                        with self.subTest(effect=effect, fps=fps, preview=preview):
                            clocks, got, _ = render(base, source, spans, fps, preview, effect)
                            self.assertEqual(clocks, [Fraction(k, fps) for k in range(len(want)*fps//60)])
                            self.assertEqual(got, want[::60//fps])

    def test_inactive_capture_events_do_not_change_edited_grid(self):
        """A native recording stores events even when both overlays are off."""
        for irregular in (False, True):
            with self.subTest(irregular=irregular), tempfile.TemporaryDirectory() as td:
                base = Path(td)
                source = base/"screen.mov"
                fixture(source, irregular=irregular)
                pts, ids, _ = decode(source)
                ticks = [int(t*60 + Fraction(1, 2)) for t in pts]
                spans = [(6, 18), (30, 60), (66, 96)]
                want = [ids[bisect_right(ticks,t)-1] for a,b in spans for t in range(a,b,2)]
                project, output = base/"project.json", base/"actual.mp4"
                # A nonempty valid capture-style event file must not inhibit
                # the restored grid when neither overlay reads its records.
                events = base/"events.json"
                events.write_text(json.dumps(dict(events=[
                    dict(t=.25, x=.2, y=.8, kind="move"),
                    dict(t=.85, x=.8, y=.8, kind="click")])))
                for preview, effect in ((False, "none"), (True, "none"),
                                        (True, "mono"), (True, "warm")):
                    spec = dict(screen=source.name, events=events.name, duration=1.6,
                                style=dict(STYLE, effect=effect),
                                segments=[dict(start=a/60,end=b/60,rate=1) for a,b in spans])
                    project.write_text(json.dumps(spec))
                    run(sys.executable,"-B",CLI,"--project",project,"--output",output,
                        "--width",W,"--height",H,"--fps",30,
                        *(["--preview-job","--quality","draft"] if preview else []))
                    frames, got, _ = decode(output)
                    self.assertEqual(frames,[Fraction(n,30) for n in range(len(want))])
                    self.assertEqual(got,want)

    def test_inactive_pointer_keeps_asset_validation_and_active_parsing(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base/"screen.mov"
            fixture(source)
            project, output = base/"project.json", base/"output.mp4"
            spec = dict(screen=source.name,events="events.json",duration=1.6,style=dict(STYLE),
                        segments=[dict(start=a/60,end=b/60,rate=1) for a,b in [(6,18),(30,60),(66,96)]])
            def attempt(success):
                project.write_text(json.dumps(spec))
                result = subprocess.run([sys.executable,"-B",CLI,"--project",project,"--output",output,
                                         "--width",str(W),"--height",str(H),"--fps","30"],
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode == 0, success, result.stderr.decode(errors="replace"))
                return result
            # Missing metadata remains an asset error even with neither
            # effect active. An unreadable JSON payload remains ignored only
            # in the pre-existing inactive path; active overlays must read it.
            output.write_bytes(b"previous output")
            self.assertNotEqual(attempt(False).returncode,0)
            self.assertEqual(output.read_bytes(),b"previous output")
            (base/"events.json").write_text("not JSON")
            attempt(True)
            original=output.read_bytes()
            for key in ("showCursor","showClicks"):
                spec["style"][key]=True
                self.assertNotEqual(attempt(False).returncode,0)
                self.assertEqual(output.read_bytes(),original)
                spec["style"][key]=False

    def test_color_grades_preserve_frame_pts_and_apply_existing_lut(self):
        # Feed the actual graph line a two-frame input with the original VFR
        # timestamps. Do not rely on the rounded PTS or pixels of a lossy export.
        stride = W*H
        y0, y1 = bytes(range(16, 240))*41 + bytes([16])*32, bytes([108])*stride
        self.assertEqual(len(y0), stride)
        u = bytes(range(16, 240))*10 + bytes([20])*(stride//4-2240)
        v = u[::-1]
        inp = y0+u+v+y1+v+u
        clips = lambda data, by: bytes(min(240,max(16,x+by)) for x in data)
        # FFmpeg’s existing default limited-range Y path clips headroom.
        clips_y = lambda data: bytes(min(235,max(16,x)) for x in data)
        for effect, expected in (
            (None, inp), ("none", inp),
            ("mono", clips_y(y0)+bytes([128])*(stride//2)+y1+bytes([128])*(stride//2)),
            ("warm", clips_y(y0)+clips(u,-11)+clips(v,7)+y1+clips(v,-11)+clips(u,7)),
        ):
            with self.subTest(effect=effect):
                style = {} if effect is None else {"effect":effect}
                validate_style(style)
                graph = Graph(Path("."), 30, edits({}, 1.6)[0])
                layer = apply(graph, "screen", style, W, H)
                filters = ["[0:v]settb=1/6000,setpts='if(N,151,17)'[screen]", *graph.lines, f"[{layer}]null[out]"]
                with tempfile.TemporaryDirectory() as td:
                    out=Path(td)/"color.nut"
                    subprocess.run([binary("ffmpeg"), "-v","error","-nostdin",
                        "-filter_complex_threads","1","-f","rawvideo","-pix_fmt","yuv420p",
                        "-s",f"{W}x{H}","-i","-","-filter_complex",";".join(filters),
                        "-map","[out]","-fps_mode","passthrough","-enc_time_base","1/6000",
                        "-threads","1","-c:v","rawvideo",out], input=inp, check=True, timeout=15)
                    doc = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "frame=best_effort_timestamp:stream=time_base", "-of", "json", out))
                    time_base = Fraction(doc["streams"][0]["time_base"])
                    frame_pts = [time_base*f["best_effort_timestamp"] for f in doc["frames"]]
                    self.assertEqual(frame_pts, [Fraction(t,6000) for t in (17,151)])
                    self.assertEqual(ffmpeg("-i",out,"-pix_fmt","yuv420p","-fps_mode","passthrough",
                                           "-threads","1","-f","rawvideo","-"), expected)
        with self.assertRaisesRegex(ValueError, "Unknown screen effect"):
            validate_style({"effect":"not-a-screen-effect"})


if __name__ == "__main__":
    unittest.main()
