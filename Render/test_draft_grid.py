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

    def test_single_ingress_guard_keeps_masked_screen_and_camera_paths(self):
        cuts = edits(dict(segments=[dict(start=.45, end=.95, rate=1)]), 1.6)[0]
        solid = Mask(.45, .8, "solid", "#000000", 1, .15, .2, .4, .4)
        plain = Graph(Path("."), 60, cuts)
        plain.video("0", "screen", {"width": W, "height": H})
        cam = Graph(Path("."), 60, cuts)
        cam.video("0", "cam", {"width": W, "height": H})
        masked = Graph(Path("."), 60, cuts)
        masked.masks = [solid]
        masked.video("0", "screen", {"width": W, "height": H})
        masked_cam = Graph(Path("."), 60, cuts)
        masked_cam.masks = [solid]
        masked_cam.video("0", "cam", {"width": W, "height": H})
        for graph in plain, cam:
            self.assertIn("if(lt(pts,450000),0,if(lt(t,0.95),1,0))", graph.lines[-1])
        for graph in masked, masked_cam:
            self.assertIn("if(lt(t,0.45),0,if(lt(t,0.95),1,0))", graph.lines[-1])
        self.assertIn("drawbox", masked.lines[-1])
        for graph in plain, cam, masked, masked_cam:
            self.assertIn("setpts='((0+max(0,T-0.45)/1))/TB'", graph.lines[-1])

    def test_single_trim_camera_ingress_retains_independent_picture_ids(self):
        # Unlike a solid-colour onset control, every camera frame has a
        # recoverable ID. The screen and camera use their own source clocks.
        # No new seek, change to camera onset, or renderer option is needed.
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            screen, camera = folder/"screen.mov", folder/"camera.mov"
            fixture(screen)
            raw = b"".join(b"".join(bytes([230 if n & (1 << b) else 24])*16
                                    for b in range(8))*128
                           for n in range(96))
            subprocess.run([binary("ffmpeg"), "-v", "error", "-nostdin",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-s", "128x128",
                            "-r", "60", "-i", "-", "-threads", "1", "-c:v", "libx264",
                            "-bf", "0", "-pix_fmt", "yuv420p", camera],
                           input=raw, check=True, timeout=20)
            delayed = folder/"delayed.mov"
            run(binary("ffmpeg"), "-v", "error", "-nostdin", "-itsoffset", "0.2",
                "-i", camera, "-map", "0:v:0", "-c", "copy", "-copyts", delayed)
            style = dict(STYLE, showCamera=True, mirrorCamera=False,
                         cameraPosition="top-left", cameraShape="square",
                         cameraScale=.5, cameraBorderWidth=0)
            cases = [(camera, 0, .45, 1, True), (camera, 0, .45, 1, False),
                     (delayed, 12, .45, 1, True), (delayed, 12, .45, 1, False),
                     (delayed, 12, .45, .5, True), (camera, 0, .450001, 1, True)]
            for cam, delay, start, rate, preview in cases:
                with self.subTest(camera=cam.name, start=start, rate=rate, preview=preview):
                    project, out = folder/"project.json", folder/"trim.mp4"
                    project.write_text(json.dumps(dict(screen=screen.name, camera=cam.name,
                        duration=1.6, style=style, segments=[dict(start=start, end=.95, rate=rate)])))
                    run(sys.executable, "-B", CLI, "--project", project, "--output", out,
                        "--width", 320, "--height", 180, "--fps", 60,
                        *(["--preview-job", "--quality", "draft"] if preview else []))
                    meta = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams",
                        "v:0", "-show_entries", "stream=time_base:frame=best_effort_timestamp",
                        "-show_streams", "-show_frames", "-of", "json", out))
                    pts = [Fraction(meta["streams"][0]["time_base"])*f["best_effort_timestamp"]
                           for f in meta["frames"]]
                    want = [i for i in range(27, 57) for _ in range(round(1/rate))]
                    self.assertEqual(pts, [Fraction(i, 60) for i in range(len(want))])
                    pixels = ffmpeg("-i", out, "-an", "-pix_fmt", "gray", "-fps_mode", "passthrough",
                                    "-threads", "1", "-f", "rawvideo", "-")
                    screen_ids = [sum(1 << b for b in range(8)
                                      if pixels[(i*180+157)*320+b*40+20] > 125)
                                  for i in range(len(want))]
                    camera_ids = [sum(1 << b for b in range(8)
                                      if pixels[(i*180+51)*320+int(6+(b+.5)*90/8)] > 125)
                                  for i in range(len(want))]
                    self.assertEqual(screen_ids, want)
                    self.assertEqual(camera_ids, [i-delay for i in want])

    def test_first_multi_cut_static_solid_uses_integer_ingress_only(self):
        # An off-grid Out still uses the original masked ingress policy.
        cuts = edits(dict(segments=[dict(start=.2, end=.7, rate=1),
                                    dict(start=1.0, end=1.250001, rate=1)]), 1.6)[0]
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
        for edge in ("0.7", "1", "1.250001"):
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

    def test_paired_camera_grid_clock_guard(self):
        from render import projected_camera_clock
        stream = dict(codec_name="h264", avg_frame_rate="60/1",
                      start_pts=3072, start_time="0.200000", time_base="1/15360")
        self.assertTrue(projected_camera_clock(Path("camera.mov"), stream))
        for changes in (dict(avg_frame_rate="60000/1001"), dict(start_pts=3073),
                        dict(start_pts=False), dict(start_time="0.200001"),
                        dict(start_pts=-1), dict(time_base="0/1"),
                        dict(time_base="broken"), dict(codec_name="hevc"),
                        dict(tags={"rotate": "90"})):
            with self.subTest(changes=changes):
                self.assertFalse(projected_camera_clock(Path("camera.mov"), {**stream, **changes}))
        self.assertFalse(projected_camera_clock(Path("camera.mkv"), stream))
        def graph(label, seek=0, end=.8, rate=1, masked=False):
            cuts = edits(dict(segments=[dict(start=.2, end=end, rate=rate),
                                        dict(start=1.2, end=1.6, rate=1)]), 1.6)[0]
            g = Graph(Path("."), 30, cuts)
            g.camera_grid = True
            g.seek_seconds = seek
            if masked:
                g.masks = [Mask(.2, .4, "solid", "#000000", 1, .1, .1, .2, .2)]
            g.video("0", label, {"width": W, "height": H})
            return "settb=1/60,fps=30" in g.lines[-1]
        for label in ("screen", "cam"):
            self.assertTrue(graph(label))
            for options in (dict(seek=1), dict(end=.81), dict(rate=2), dict(masked=True)):
                with self.subTest(label=label, options=options):
                    self.assertFalse(graph(label, **options))

    def test_paired_camera_grid_keeps_even_projected_pictures(self):
        # Actual camera pictures (not a solid badge), including irregular
        # decoded timestamps with the same nominal 60 fps average.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            screen = base/"screen.mov"
            source_raw = b"".join(b"".join(bytes([230 if n & (1<<b) else 20])*16
                                              for b in range(8))*72 for n in range(96))
            subprocess.run([binary("ffmpeg"), "-v", "error", "-nostdin",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-s", "128x72",
                            "-r", "60", "-i", "-", "-threads", "1", "-c:v", "libx264",
                            "-bf", "0", "-pix_fmt", "yuv420p", screen],
                           input=source_raw, check=True, timeout=20)
            green = bytes([20, 205, 30]) * 128 * 32
            raw = b"".join(green + b"".join(bytes([v, v, v])*16
                for v in (230 if n & (1 << b) else 20 for b in range(8)))*64 + green
                for n in range(96))
            cfr, vfr, late = base/"camera.mov", base/"vfr.mov", base/"late.mov"
            for cam, extra in (
                (cfr, []),
                (vfr, ["-vf", "settb=1/6000,setpts='N*100+if(eq(mod(N,6),1),61,if(eq(mod(N,6),4),-55,0))'",
                        "-fps_mode", "passthrough", "-enc_time_base", "1/6000",
                        "-video_track_timescale", "6000", "-bsf:v", "setts=duration=100"])):
                subprocess.run([binary("ffmpeg"), "-v", "error", "-nostdin",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "128x128",
                    "-r", "60", "-i", "-", *extra, "-threads", "1", "-c:v", "libx264",
                    "-bf", "0", "-pix_fmt", "yuv420p", cam], input=raw, check=True, timeout=20)
            run(binary("ffmpeg"), "-v", "error", "-nostdin", "-itsoffset", "0.2",
                "-i", vfr, "-map", "0:v:0", "-c", "copy", "-copyts", late)
            style = dict(STYLE, showCamera=True, cameraAvoidClicks=False,
                         mirrorCamera=False, cameraPosition="top-left",
                         cameraShape="square", cameraScale=.5, cameraBorderWidth=0)
            spans = [(6, 18), (30, 60), (66, 96)]
            segs = [dict(start=a/60, end=b/60, rate=1) for a,b in spans]
            want60 = [t for a,b in spans for t in range(a,b)]
            for cam, delay in ((cfr, Fraction(0)), (late, Fraction(1,5))):
                src = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams",
                    "v:0", "-show_entries", "stream=avg_frame_rate,time_base:frame=best_effort_timestamp",
                    "-show_streams", "-show_frames", "-of", "json", cam))
                vs = src["streams"][0]
                pts = [Fraction(vs["time_base"])*q["best_effort_timestamp"] for q in src["frames"]]
                self.assertEqual(Fraction(vs["avg_frame_rate"]), 60)
                self.assertEqual(pts[0], delay)
                if delay:
                    self.assertGreater(len(set(b-a for a,b in zip(pts,pts[1:]))), 2)
                pixels = ffmpeg("-i", cam, "-an", "-pix_fmt", "gray", "-threads", "1",
                                "-fps_mode", "passthrough", "-f", "rawvideo", "-")
                ids = [sum(1<<b for b in range(8) if pixels[(i*128+64)*128+b*16+8]>125)
                       for i in range(len(pts))]
                self.assertEqual(ids, list(range(96)))
                ticks = [int(t*60+Fraction(1,2)) for t in pts]
                for fps, preview in ((30, True), (30, False), (60, False)):
                    with self.subTest(camera=cam.name,fps=fps,preview=preview):
                        p,out = base/"project.json", base/"paired.mp4"
                        p.write_text(json.dumps(dict(screen=screen.name, camera=cam.name,
                                     duration=1.6, style=style, segments=segs)))
                        run(sys.executable, "-B", CLI, "--project", p, "--output", out,
                            "--width", 320, "--height", 180, "--fps", fps,
                            *(["--preview-job", "--quality", "draft"] if preview else []))
                        meta = json.loads(run(binary("ffprobe"), "-v", "error", "-select_streams",
                            "v:0", "-show_entries", "stream=time_base:frame=best_effort_timestamp",
                            "-show_streams", "-show_frames", "-of", "json", out))
                        out_pts = [Fraction(meta["streams"][0]["time_base"])*f["best_effort_timestamp"]
                                   for f in meta["frames"]]
                        wanted = want60[::60//fps]
                        self.assertEqual(out_pts,[Fraction(i,fps) for i in range(len(wanted))])
                        rgb = ffmpeg("-i",out,"-an","-pix_fmt","rgb24","-fps_mode","passthrough",
                                    "-threads","1","-f","rawvideo","-")
                        def pixel(i,y,x,c=0):return rgb[((i*180+y)*320+x)*3+c]
                        screen_ids = [sum(1<<b for b in range(8) if pixel(i,157,b*40+20)>125)
                                      for i in range(len(wanted))]
                        visible = [pixel(i,82,14,1)>140 and pixel(i,82,14,1)>pixel(i,82,14)+50
                                   for i in range(len(wanted))]
                        cam_ids = [sum(1<<b for b in range(8) if pixel(i,51,int(6+(b+.5)*90/8))>125)
                                   if visible[i] else None for i in range(len(wanted))]
                        expected_cam = [ids[max(0,bisect_right(ticks,t)-1)]
                                        if Fraction(t,60)>=delay else None for t in wanted]
                        self.assertEqual(screen_ids,wanted)
                        self.assertEqual(cam_ids,expected_cam)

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

    def test_active_natural_pointer_uses_the_edited_screen_grid(self):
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
                events = base/"events.json"
                # Actual overlay events placed below the independent frame-ID row.
                events.write_text(json.dumps(dict(events=[
                    dict(t=n/60,x=.2+.6*(n%9)/8,y=.94,kind="click" if n in (8,24,34,70) else "move")
                    for n in range(96)])))
                for cursor, clicks in ((True, False), (False, True), (True, True)):
                    for preview in (False, True):
                        with self.subTest(cursor=cursor, clicks=clicks, preview=preview):
                            spec = dict(screen=source.name, events=events.name, duration=1.6,
                                        style=dict(STYLE, showCursor=cursor, showClicks=clicks),
                                        segments=[dict(start=a/60,end=b/60,rate=1) for a,b in spans])
                            project.write_text(json.dumps(spec))
                            run(sys.executable,"-B",CLI,"--project",project,"--output",output,
                                "--width",W,"--height",H,"--fps",30,
                                *(["--preview-job","--quality","draft"] if preview else []))
                            frames, got, _ = decode(output)
                            self.assertEqual(frames,[Fraction(n,30) for n in range(len(want))])
                            self.assertEqual(got,want)

    def test_active_pointer_overlays_meet_moving_source_target(self):
        # A target moving 18 source pixels per tick makes a one-tick
        # sampling error visible without inferring it from output PTS.
        width, height = 320, 180
        def position(n):
            return (60+18*(n%10), 60+5*(n%3))
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            raw = bytearray()
            records = []
            for n in range(96):
                x,y = position(n)
                plane = bytearray(bytes([25,55,95])*(width*height))
                for row in range(y-9,y+10):
                    at = (row*width+x-9)*3
                    plane[at:at+19*3] = bytes([30,230,30])*19
                for row in range(115,142):
                    at = row*width*3
                    plane[at:at+width*3] = b"".join(bytes([225 if n&(1<<b) else 20])*120 for b in range(8))
                raw.extend(plane)
                kind = "click" if n in (8,24,34,64,70) else "hide" if n in (44,45) else "move"
                records.append(dict(t=n/60,x=x/width,y=y/height,kind=kind))
            src,events,project,out = [base/name for name in ("screen.mov","events.json","project.json","output.mp4")]
            subprocess.run([binary("ffmpeg"),"-v","error","-nostdin","-f","rawvideo","-pix_fmt","rgb24",
                "-s","320x180","-r","60","-i","-","-threads","1","-c:v","libx264","-bf","0",
                "-pix_fmt","yuv420p",src],input=raw,check=True,timeout=20)
            events.write_text(json.dumps(dict(events=records)))
            spans = [(6,18),(30,60),(66,96)]
            project.write_text(json.dumps(dict(screen=src.name,events=events.name,duration=1.6,
                style=dict(STYLE,showCursor=True,showClicks=True,cursorScale=3,cursorSmoothing=0,clickColor="#FF00FF"),
                segments=[dict(start=a/60,end=b/60,rate=1) for a,b in spans])))
            want=[n for a,b in spans for n in range(a,b,2)]
            for preview in (False,True):
                with self.subTest(preview=preview):
                    run(sys.executable,"-B",CLI,"--project",project,"--output",out,
                        "--width",width,"--height",height,"--fps",30,
                        *(["--preview-job","--quality","draft"] if preview else []))
                    rgb=ffmpeg("-i",out,"-an","-pix_fmt","rgb24","-fps_mode","passthrough","-threads","1","-f","rawvideo","-")
                    stride=width*height*3
                    self.assertEqual(len(rgb),stride*len(want))
                    for i,n in enumerate(want):
                        frame=rgb[i*stride:(i+1)*stride]
                        ident=sum(1<<b for b in range(8) if frame[(127*width+b*40+20)*3]>125)
                        self.assertEqual(ident,n)
                        x,y=position(n)
                        green,white,pink=[],[],[]
                        for sy in range(35,110):
                            for sx in range(30,300):
                                at=(sy*width+sx)*3
                                r,g,b=frame[at:at+3]
                                if g>130 and g-r>65 and g-b>65:green.append((sx,sy))
                                if min(r,g,b)>165 and max(r,g,b)-min(r,g,b)<45:white.append((sx,sy))
                                if r>130 and b>130 and r-g>65 and b-g>65:pink.append((sx,sy))
                        self.assertTrue(green)
                        gx,gy=zip(*green)
                        self.assertLessEqual(abs((min(gx)+max(gx))/2-x),2)
                        self.assertLessEqual(abs((min(gy)+max(gy))/2-y),2)
                        if n==44:
                            self.assertFalse(white)
                        else:
                            self.assertTrue(white)
                            ax,ay=zip(*white)
                            self.assertLessEqual(abs(min(ax)-x),6)
                            self.assertLessEqual(abs(min(ay)-y),10)
                        if n in (8,34,70):
                            self.assertTrue(pink)
                            px,py=zip(*pink)
                            self.assertLessEqual(abs((min(px)+max(px))/2-x),4)
                            self.assertLessEqual(abs((min(py)+max(py))/2-y),4)
                        if n in (6,30,66):
                            self.assertFalse(pink)  # Removed or prior-clip click cannot cross the seam.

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
