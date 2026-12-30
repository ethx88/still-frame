#!/usr/bin/env python3
"""Stillframe: local, non-destructive render to MP4 or GIF using FFmpeg 7+."""
import argparse
import errno
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import art
import visuals
import tracked
import av_enhance
import draft_seek
from motion import (Cut, Motion, Zoom, click_tracks, cursor_tracks, number as fmt,
                    path_expression, source_runs, tree)


def binary(name):
    explicit = os.environ.get("STILLFRAME_" + name.upper())
    if explicit:
        path = shutil.which(explicit)
        if not path:
            raise ValueError("Cannot find configured " + name)
        return str(Path(path).absolute())
    for prefix in ("/opt/homebrew", "/usr/local"):
        exe = Path(prefix) / "opt" / "ffmpeg-full" / "bin" / name
        if exe.is_file():
            return str(exe)
    exe = shutil.which(name)
    if not exe:
        raise ValueError(f"{name} not found. Install FFmpeg 7+ (on macOS: brew install ffmpeg-full).")
    return str(Path(exe).absolute())


def probe(path):
    args = [binary("ffprobe"), "-v", "error", "-protocol_whitelist", "file",
            "-show_entries", "stream=codec_type,codec_name,profile,pix_fmt,width,height,coded_width,coded_height,avg_frame_rate,start_time,nb_frames,start_pts,duration_ts,time_base,sample_rate:stream_tags=rotate:stream_side_data=side_data_type,displaymatrix,rotation:format=duration",
            "-of", "json", str(path)]
    proc = subprocess.run(args, capture_output=True, timeout=45)
    if proc.returncode:
        raise ValueError("Cannot read " + path.name + ": " + proc.stderr.decode(errors="replace")[-500:])
    meta = json.loads(proc.stdout)
    streams = {}
    for stream in meta.get("streams", []):
        streams.setdefault(stream["codec_type"], stream)
    return streams, meta.get("format", {}).get("duration")


def draft_decoder_threads(source, *, preview_draft, has_masks):
    """Bound screen decoder memory on the measured class of high-rate drafts."""
    if (not preview_draft or has_masks or
            os.environ.get("STILLFRAME_LIMIT_DRAFT_DECODER", "1") != "1"):
        return 0
    codec = source.get("codec_name")
    if codec not in ("h264", "hevc"):
        return 0
    try:
        rate = Fraction(source["avg_frame_rate"])
        if codec == "hevc":
            # Only the measured 4K landscape Main 8-bit, exact-average 60
            # class. Main 10 stays on auto because its timing trade-off was
            # not acceptable. An average rate is not proof of physical CFR.
            measured = (source.get("profile") == "Main" and
                        source.get("pix_fmt") == "yuv420p")
            return 4 if (measured and rate == 60 and
                         (source["width"], source["height"]) == (3840, 2160) and
                         (source.get("coded_width"), source.get("coded_height")) == (3840, 2160) and
                         mask_source_upright(source)) else 0
        # The measured exact averages 30 and 30000/1001 are not claims
        # of CFR; preserve the older >=50 gate and other exclusions.
        if (source["width"] * source["height"] >= 3840 * 2160 and
                (rate in (Fraction(30000, 1001), 30) or rate >= 50) and mask_source_upright(source)):
            return 4
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        pass
    return 0


def draft_seek_cut_count(cuts, fps, assets, style, zooms, subtitles):
    """Keep the late Motion Draft gate based on effective cuts in plain edits."""
    count = len(cuts)
    if (count <= 8 or fps != 60 or zooms or subtitles or
            assets.keys() - {"screen", "events"} or
            ("events" in assets and (style.get("showCursor", True) or style.get("showClicks", True))) or
            any(c.rate != 1 for c in cuts)):
        return count
    # A touching 1× Split has already been coalesced by both the screen
    # and audio graphs. Do not enter the more permissive single-cut gate.
    effective = len(source_runs(cuts))
    return effective if 2 <= effective <= 8 else count


def fast_draft_audio_valid(stream, expected_duration):
    """Verify the presented AAC interval, independent of the video/container duration."""
    try:
        if stream["codec_name"] != "aac" or int(stream["sample_rate"]) != 48000:
            return False
        step = Fraction(stream["time_base"])
        start = int(stream["start_pts"]) * step
        actual = int(stream["duration_ts"]) * step
        # AAC packets can span 1024 samples; an MP4 edit list can round that
        # presentation boundary by a further millisecond.
        return (0 < step <= 1 and abs(start) <= Fraction(1,1000) and actual > 0 and
                abs(actual-expected_duration) <= Fraction(25,1000))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False


def mask_source_upright(stream):
    """Only allow transforms that preserve the stored mask coordinate system.

    FFmpeg may autorotate video before filters but reports coded dimensions.
    Reject ambiguous transforms before creating an edited output.
    """
    legacy = stream.get("tags", {}).get("rotate")
    if legacy is not None:
        try:
            if not math.isfinite(float(legacy)) or float(legacy) % 360 != 0:
                return False
        except (TypeError, ValueError):
            return False
    for info in stream.get("side_data_list", []):
        if info.get("side_data_type") != "Display Matrix":
            continue
        text = info.get("displaymatrix")
        if not isinstance(text, str):
            return False
        try:
            entries = [int(n) for row in text.strip().splitlines() for n in row.split(":",1)[1].split()]
        except (IndexError, ValueError):
            return False
        if entries != [65536, 0, 0, 0, 65536, 0, 0, 0, 1073741824]:
            return False
    return True


def numeric(value, name, lo, hi):
    if type(value) not in (int, float) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f"{name} must be a number in [{lo}, {hi}].")
    return float(value)


def start_time(stream, duration):
    # AVAssetWriter can put an empty edit before late camera / audio tracks.
    # FFmpeg rebases separate files; restore the original host-clock offset.
    delay = float(stream.get("start_time", 0) or 0)
    if not math.isfinite(delay):
        raise ValueError("Invalid media stream offset.")
    return fmt(max(0, min(delay, duration)))


def projected_camera_clock(path, stream):
    """Admit only a consistent nominal 60 Hz H.264 source clock.

    This is not a CFR assertion. The graph first projects actual picture
    PTS (including VFR) to 60 Hz; an aligned positive origin keeps the
    existing camera-availability calculation on that same grid.
    """
    if (path.suffix.lower() not in (".mov", ".mp4") or
            stream.get("codec_name") != "h264" or not mask_source_upright(stream)):
        return False
    try:
        rate = Fraction(stream["avg_frame_rate"])
        tick = stream["start_pts"]
        base = Fraction(stream["time_base"])
        declared = Fraction(stream["start_time"])
        if type(tick) is not int or tick < 0 or not 0 < base <= 1:
            return False
        start = tick * base
        return (rate == 60 and declared >= 0 and
                abs(start - declared) <= Fraction(1, 2_000_000) and
                (start * 60).denominator == 1)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False


def exact_speed_cuts(cuts):
    """The already projected source ticks map to an exact 120 Hz edit grid."""
    if len(cuts) < 2 or not any(c.rate == 2 for c in cuts):
        return False
    elapsed = Fraction(0)
    for cut in cuts:
        a, b, rate, offset = (Fraction(str(v)) for v in
                              (cut.start, cut.end, cut.rate, cut.offset))
        # Only exact AVTB source edges and whole 60 Hz output ranges.
        # Do not approximate a user's fractional edge or accumulated offset.
        if (rate not in (Fraction(1, 2), 1, 2) or
                any((t * 60).denominator != 1 or
                    (t * 1_000_000).denominator != 1 for t in (a, b)) or
                offset != elapsed):
            return False
        length = (b - a) / rate
        if (length * 60).denominator != 1:
            return False
        elapsed += length
    return True


def exact_emitted_speed_cuts(cuts):
    """Admit only the original accumulated float clock emitted exactly."""
    # The legacy exact-offset gate stays intact. This narrower repair
    # admits real 1x/2x project cuts when binary accumulation changes
    # the representation but the existing emitted clock is still exact.
    if {cut.rate for cut in cuts} != {1, 2} or cuts[-1].end > 24 * 3600:
        return False
    elapsed = Fraction(0)
    accumulated = 0
    for cut in cuts:
        a, b, rate = (Fraction(str(v)) for v in
                      (cut.start, cut.end, cut.rate))
        if (cut.offset != accumulated or
                any((t * 60).denominator != 1 or
                    (t * 1_000_000).denominator != 1
                    for t in (a, b)) or
                Fraction(fmt(cut.start)) != a or
                Fraction(fmt(cut.end)) != b or
                Fraction(fmt(cut.offset)) != elapsed):
            return False
        length = (b - a) / rate
        if (length * 60).denominator != 1:
            return False
        elapsed += length
        accumulated = cut.stop
        if Fraction(fmt(accumulated)) != elapsed:
            return False
    return True


def exact_mixed_four_cuts(cuts):
    """Restrict the projected 1x/4x edit clock to exact 240 Hz ticks."""
    # The source is already projected to 60 Hz, not assumed to be CFR.
    # Bound timestamp magnitude as well as exact decimal alignment. Over
    # 24 hours the AVTB microsecond quantization and floating arithmetic
    # are far below half of a 240 Hz tick.
    if {cut.rate for cut in cuts} != {1, 4} or cuts[-1].end > 24 * 3600:
        return False
    elapsed = Fraction(0)
    for cut in cuts:
        a, b, rate, offset = (Fraction(str(v)) for v in
                              (cut.start, cut.end, cut.rate, cut.offset))
        if (any((t * 60).denominator != 1 or
                (t * 1_000_000).denominator != 1 for t in (a, b)) or
                offset != elapsed):
            return False
        length = (b - a) / rate
        if (length * 60).denominator != 1:
            return False
        elapsed += length
    return True


def exact_hevc_unity_cuts(cuts):
    """Exact emitted 30 Hz edit boundaries for gapped projected 60 Hz 1x runs."""
    if len(cuts) < 2 or cuts[-1].end > 24 * 3600:
        return False
    elapsed = Fraction(0)
    accumulated = 0
    previous = None
    for cut in cuts:
        a, b = (Fraction(str(v)) for v in (cut.start, cut.end))
        # Keep the original recurrence and actual decimal expressions. Do
        # not extend this branch to touching splits or approximate edges.
        if (cut.rate != 1 or a < 0 or b <= a or
                (previous is not None and a <= previous) or
                cut.offset != accumulated or
                any((t * hz).denominator != 1
                    for t in (a, b) for hz in (30, 1_000_000)) or
                Fraction(fmt(cut.start)) != a or Fraction(fmt(cut.end)) != b or
                Fraction(fmt(cut.offset)) != elapsed):
            return False
        elapsed += b - a
        accumulated = cut.stop
        if Fraction(fmt(accumulated)) != elapsed:
            return False
        previous = b
    return True


def first_camera_frame(path, stream, cuts, fps, frames):
    """Hide the first-frame clones from fps without discarding real black frames."""
    # A late camera may begin with an empty edit. Only use
    # consistent H.264 MOV/MP4 stream clocks, never format duration or color.
    if path.suffix.lower() not in (".mov", ".mp4") or stream.get("codec_name") != "h264":
        return 0
    try:
        ticks = stream["start_pts"]
        if type(ticks) is not int or ticks <= 0:
            return 0
        scale = Fraction(stream["time_base"])
        stamp = Fraction(stream["start_time"])
        first = ticks * scale
        if not 0 < scale <= 1 or stamp <= 0 or abs(first - stamp) > Fraction(1, 2_000_000):
            return 0
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return 0

    # Map the first usable sample into the first overlapping kept slice.
    # A gap uses the next slice's offset; a screen-only seek does not enter
    # this clock. Avoid a spurious extra frame at decimal cut boundaries.
    for cut in cuts:
        if first < Fraction(str(cut.end)):
            delta = max(0, first - Fraction(str(cut.start)))
            elapsed = Fraction(str(cut.offset)) + delta / Fraction(str(cut.rate))
            return min(frames, math.ceil((elapsed * fps).limit_denominator(10**12)))
    return frames  # Every kept frame precedes the camera.



def asset(base, filename):
    if not isinstance(filename, str) or not filename or Path(filename).is_absolute():
        raise ValueError("Media must be a relative project path.")
    path = (base / filename).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("Missing or external project asset: " + filename)
    return path


def omit_missing_camera(base, project, style):
    # The bridge records only this canonical filename. Permit the absent
    # optional file only when the user explicitly excludes it. lstat sees
    # dangling links and directories, which must still use normal validation.
    if project.get("camera") != "camera.mov" or style.get("showCamera") is not False:
        return None
    reference = base / "camera.mov"
    try:
        reference.lstat()
    except FileNotFoundError:
        return reference
    return None


def omit_missing_muted_mic(base, project, style):
    # Only an explicitly muted, genuinely absent canonical track is optional.
    gain = style.get("micVolume")
    if project.get("mic") != "mic.m4a" or type(gain) not in (int, float) or gain != 0:
        return None
    reference = base / "mic.m4a"
    try:
        reference.lstat()
    except FileNotFoundError:
        return reference
    # Existing directories, links and damaged files keep normal validation.
    return None


def spans(items, duration):
    if not isinstance(items, list):
        raise ValueError("Expected a list of edits.")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid edit.")
        a = numeric(item["start"], "start", 0, duration)
        b = numeric(item["end"], "end", 0, duration)
        if b <= a:
            raise ValueError("An edit ends before or at its start.")
        yield a, b, item


def edits(p, duration):
    cuts, zooms, subtitles = [], [], []
    default = [{"start": 0, "end": duration}]
    for a, b, seg in spans(p.get("segments", default), duration):
        if cuts and a < cuts[-1].end:
            raise ValueError("Video segments must not overlap or be out of order.")
        rate = numeric(seg.get("rate", 1), "rate", .125, 16)
        cuts.append(Cut(a, b, rate, cuts[-1].stop if cuts else 0))
    if not cuts:
        raise ValueError("Keep at least one segment.")
    for a, b, z in spans(p.get("zooms", []), duration):
        zooms.append(Zoom(a, b, numeric(z["x"], "zoom x", 0, 1),
                          numeric(z["y"], "zoom y", 0, 1), numeric(z["scale"], "zoom scale", 1, 8)))
    for a, b, row in spans(p.get("captions", []), duration):
        text = row["text"]
        if not isinstance(text, str) or not text.strip() or "\0" in text:
            raise ValueError("Caption text cannot be empty or contain NUL.")
        subtitles.append((a, b, text))
    return cuts, zooms, subtitles


def events(path):
    obj = json.loads(path.read_text(encoding="utf8"))
    result = []
    for e in obj["events"]:
        if not isinstance(e, dict):
            continue
        try:
            kind = e["kind"]
            if kind not in ("click", "move", "hide", "down", "up", "mousedown", "drag"):
                continue
            t = numeric(e["t"], "event time", 0, 1e8)
            x = numeric(e.get("x", 0), "event x", 0, 1)
            y = numeric(e.get("y", 0), "event y", 0, 1)
            result.append((t, x, y, kind))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(result, key=lambda v: v[0])


def even(x):
    return max(2, round(x / 2) * 2)


def dimensions(style, source_w, source_h, args, gif):
    aspect = style.get("aspect", "16:9")
    if aspect in ("source", "original", "auto"):
        ratio = source_w / source_h
    elif isinstance(aspect, str) and re.fullmatch(r"[1-9]\d{0,4}:[1-9]\d{0,4}", aspect):
        x, y = map(int, aspect.split(":"))
        ratio = x / y
    else:
        raise ValueError("Aspect must be W:H or source.")
    w, h = args.width, args.height
    if w is not None and h is None:
        h = even(w / ratio)
    elif h is not None and w is None:
        w = even(h * ratio)
    elif w is None:
        source_aspect = aspect in ("source", "original", "auto")
        # The bridge can leave Original-aspect sizing to the renderer for
        # legacy projects without recorded dimensions or very thin sources.
        # Keep the normal Draft budget; only the output canvas may be padded.
        source_draft = source_aspect and getattr(args, "preview_job", False)
        edge = 960 if gif or source_draft else 1920
        w, h = (edge, even(edge/ratio)) if ratio >= 1 else (even(edge*ratio), edge)
        if source_aspect:
            w, h = max(64, w), max(64, h)
    if any(n % 2 or not 64 <= n <= 4096 for n in (w, h)):
        raise ValueError("Width and height must be even, from 64 to 4096 px.")
    return w, h


def tempo(rate):
    while rate > 2:
        yield "atempo=2"
        rate /= 2
    while rate < .5:
        yield "atempo=0.5"
        rate *= 2
    if abs(rate-1) > 1e-8:
        yield "atempo=" + fmt(rate)


class Graph:
    def __init__(self, tmp, fps, cuts):
        self.tmp, self.fps, self.cuts = tmp, fps, cuts
        self.duration = cuts[-1].stop
        self.frames = max(1, round(self.duration * fps))
        self.inputs, self.lines, self.count = [], [], 0
        self.masks, self.draft = [], False
        self.plain_grid = False
        self.hevc_unity_grid = False
        self.camera_grid = False
        self.single_grid = False
        self.speed_grid = False
        self.emitted_speed_grid = False
        self.captioned_emitted_speed_grid = False
        self.four_grid = False
        self.seek_seconds, self.allow_seek = 0, False
        self.grouped_audio = False

    def input(self, path, still=False, seek=0, decoder_threads=0):
        label = str(self.count)
        self.count += 1
        if still:
            self.inputs += ["-framerate", str(self.fps)]
        if seek:
            self.inputs += draft_seek.seek_args(seek)
        if decoder_threads:
            # Input option only. Do not change the encoder or other streams.
            self.inputs += ["-threads:v", str(decoder_threads)]
        self.inputs += ["-protocol_whitelist", "file", "-i", str(path)]
        return label

    def graphic(self, name):
        return "[" + self.input(self.tmp/name, True) + ":v:0]"

    def add(self, text):
        self.lines.append(text)

    def video(self, index, label, stream, style=None):
        # Keep source timestamps until after cutting. A single ordered select
        # avoids buffering a separate decoded copy of the video for every cut.
        end = fmt(self.cuts[-1].end)
        delay = start_time(stream, self.cuts[-1].end)
        covers = visuals.source_covers(self.masks, stream) if label == "screen" else ""
        # A same-rate touching split adds no video cut. Keep the original
        # sampling path intact whenever a source mask is present.
        cuts = self.cuts
        if not self.masks and len(cuts)>1:
            runs = source_runs(cuts)
            if len(runs)<len(cuts):
                cuts = [Cut(start, end, rate, offset) for start, end, rate, offset, _ in runs]
        cut = cuts[0]
        tracking = label == "screen" and any(m.tracking for m in self.masks)
        if len(cuts) == 1 and cut.start == 0 and cut.rate == 1 and not covers and not tracking:
            self.add(f"[{index}:v:0]setpts=PTS-STARTPTS+{delay}/TB,"
                     f"tpad=stop_mode=clone:stop=1,fps={self.fps}:start_time=0:eof_action=pass,"
                     f"tpad=stop_mode=clone:stop={self.frames},trim=end_frame={self.frames},"
                     f"settb=1/{self.fps},setpts=N,setsar=1[{label}]")
            return
        seek = self.seek_seconds if label == "screen" else 0
        restore_pts = "" if seek else f"setpts=PTS-STARTPTS+{delay}/TB,"
        chain = (f"[{index}:v:0]{restore_pts}"
                 f"tpad=stop_mode=clone:stop=1,fps=60:start_time={seek},"
                 f"tpad=stop_mode=clone:stop_duration={end},"
                 f"trim=end_frame={math.ceil(self.cuts[-1].end*60)-seek*60},settb=AVTB")
        selections, clocks = [], []
        # AVTB has integer microsecond PTS. Compare the same tick edges when
        # selecting source frames and when choosing their output clock. The
        # seconds variables can round a frame just below its own cut boundary.
        # For masked 60 Hz edits admit only exact projected source ticks
        # that are also integer AVTB timestamps, with no speed changes or
        # input seek. Fractional In still needs its legacy covering picture.
        # Do not infer CFR from metadata: fps=60 already projected source PTS.
        masked_exact60 = (bool(self.masks) and self.fps == 60 and not self.seek_seconds and
                          len(cuts) > 1 and all(c.rate == 1 for c in cuts) and
                          all((Fraction(str(t)) * hz).denominator == 1
                              for c in cuts for t in (c.start, c.end)
                              for hz in (60, 1_000_000)))
        integer_cuts = masked_exact60 or (not self.masks and len(cuts)>1 and all(
            abs(t*1_000_000-round(t*1_000_000))<1e-7
            for cut in cuts for t in (cut.start,cut.end)))
        for c in cuts:
            # The sample covering the exact in-point may have started a
            # fraction of a frame earlier. Keep that sample for short edits.
            start = c.start if masked_exact60 else math.floor(c.start * 60 + 1e-7) / 60
            if selections:
                start = max(start, selections[-1][0])
            start = round(start, 6)
            selections.extend([(start, "1"), (c.end, "0")])
            clocks.append((start, f"({fmt(c.offset)}+max(0,T-{fmt(c.start)})/{fmt(c.rate)})"))
        if selections[0][0] > 0:
            selections.insert(0, (0, "0"))
        if integer_cuts:
            selections = [(round(t*1_000_000),expr) for t,expr in selections]
            clocks = [(round(t*1_000_000),expr) for t,expr in clocks]
        multi_static_solid = (label == "screen" and len(cuts) > 1 and
                              bool(self.masks) and not tracking and all(
                                  mask.kind == "solid" for mask in self.masks))
        single_unmasked = (label in ("screen", "cam") and
                           not self.masks and len(cuts) == 1)
        if not integer_cuts and selections[0][1] == "0" and (multi_static_solid or single_unmasked):
            # The first admitted 60 Hz source tick is represented exactly in
            # AVTB. Seconds can round that tick just below its own threshold,
            # dropping the first retained screen or camera picture. Keep
            # later edges, exclusive Out, clip clocks and cover stages.
            # All masked camera paths, tracking and non-solid masks keep
            # their previous selection policy.
            first_pts = round(selections[1][0] * 1_000_000)
            selection = f"if(lt(pts,{first_pts}),0,{tree(selections[1:], 't')})"
        else:
            selection = tree(selections, "pts" if integer_cuts else "t")
        chain += f",select='{selection}'{covers}"
        if tracking:
            self.add(chain + "[source60]")
            src = tracked.compose(self, "source60", style, stream["width"], stream["height"])
            # Keep all source-clock masking before retiming. A framesync
            # filter may negotiate a different TB; the integer branch
            # below must compare AVTB again, not that filter's tick units.
            chain = f"[{src}]" + ("settb=AVTB," if masked_exact60 else "")
        else:
            chain += ","
        clock = f"({tree(clocks,'PTS' if integer_cuts else 'T')})/TB"
        # fps=60 above has already projected actual input PTS onto 60 Hz,
        # including for VFR. On a 30 Hz-aligned 1x edit, each odd tick is
        # exactly halfway between output ticks. AVTB can round it just below
        # the tie, alternating between one and three ticks of motion.
        # Restore the lattice *after* the unchanged cut and clock decisions.
        # The camera and screen must restore together. If screen-only
        # input seeking were selected, retain the old policy on both.
        grid_track = ((self.plain_grid and label == "screen") or
                      (self.camera_grid and not self.seek_seconds and label in ("screen", "cam")))
        # A nonzero single trim also projects to the 60 Hz source and
        # exact 30 Hz edit lattice. Keep its existing ingress/Out selection;
        # restore only the timestamps after that selection. Require exact
        # decimal AVTB and 30 Hz edges, not an approximate nearby trim.
        single_grid = (self.single_grid and self.fps == 30 and not self.masks and len(self.cuts) == 1 and
                       cut.start > 0 and cut.rate == 1 and
                       all((Fraction(str(t)) * hz).denominator == 1
                           for t in (cut.start, cut.end) for hz in (30, 1_000_000)))
        restore_grid = (grid_track and not seek and
                        (single_grid or (integer_cuts and
                         all(c.rate == 1 and t == round(t * 30) / 30
                             for c in self.cuts for t in (c.start, c.end)))))
        # HEVC30 uses the same already-projected 60 Hz lattice only on a
        # separate, narrower manual plain gapped unity path. The original
        # integer source admission and emitted edit expression stay intact.
        restore_hevc_unity = (self.hevc_unity_grid and label == "screen" and
                              self.fps == 30 and not seek and integer_cuts and
                              exact_hevc_unity_cuts(self.cuts))
        # At 2×, projected source ticks lie on the 120 Hz edit lattice.
        # Only restore that lattice when every original retained range maps
        # exactly to a whole 60 Hz output interval. Otherwise keep AVTB.
        restore_speed = (self.speed_grid and label == "screen" and self.fps == 60 and
                         not seek and integer_cuts and
                         (exact_speed_cuts(self.cuts) or
                          (self.emitted_speed_grid and exact_emitted_speed_cuts(self.cuts))))
        # A mixed 1x/4x edit has quarter-tick ties instead. Keep the
        # existing source admission, edit clocks and 1/120 path intact;
        # only restore the mathematically exact projected 240 Hz lattice.
        restore_four = (self.four_grid and label == "screen" and self.fps == 60 and
                        not seek and integer_cuts and exact_mixed_four_cuts(self.cuts))
        # Burned captions consume the final zero-origin CFR grid. Only
        # the separately admitted plain caption canvas may reuse the exact
        # emitted 1x/2x lattice; never enable the older speed/4x branches.
        restore_caption_speed = (self.captioned_emitted_speed_grid and label == "screen" and
                                 self.fps == 60 and not seek and integer_cuts and
                                 exact_emitted_speed_cuts(self.cuts))
        grid = ("settb=1/240," if restore_four else
                "settb=1/120," if restore_speed or restore_caption_speed else
                "settb=1/60," if restore_grid or restore_hevc_unity else "")
        self.add(chain + f"setpts='{clock}',{grid}"
                 f"fps={self.fps}:start_time=0:eof_action=pass,tpad=stop_mode=clone:stop={self.frames},"
                 f"trim=end_frame={self.frames},settb=1/{self.fps},setpts=N,setsar=1[{label}]")

    def use_audio_groups(self, streams, style):
        # First preview attempt only, with both measured tracks actually in
        # the mix. Keep single-track, transformed and masked jobs unchanged.
        if (not self.allow_seek or not self.draft or self.masks or
                style.get("micNoiseReduction") or style.get("normalizeAudio") or
                not all(os.environ.get(key, "1") == "1" for key in (
                    "STILLFRAME_FAST_DRAFT", "STILLFRAME_FAST_DRAFT_AUDIO",
                    "STILLFRAME_DRAFT_AUDIO_GROUPS"))):
            return False
        for key, gain in (("screen", "systemVolume"), ("mic", "micVolume")):
            track = streams.get(key, {}).get("audio", {})
            if (not style.get(gain, 1) or track.get("codec_name") != "aac" or
                    track.get("sample_rate") not in ("44100", "48000") or
                    float(track.get("start_time") or 0) < 0):
                return False

        # A flat split feeds the entire prefix up to each branch's end.
        # Count that work after merging touching cuts. Avoid fractional
        # source samples and sub-5ms output boundaries: packet PTS can differ
        # there even when decoded PCM matches.
        runs = source_runs(self.cuts)
        if len(runs) < 96 or sum(run[1] for run in runs) < 2000:
            return False
        def aligned(t, hz):
            return abs(t*hz - round(t*hz)) < 1e-7
        return all(rate in (.5, 1, 2) and aligned(a, 48000) and aligned(b, 48000)
                   and aligned(start, 200) and aligned(end, 200)
                   and round(end*200) > round(start*200)
                   for a, b, rate, start, end in runs)

    def audio_split(self, label, runs):
        outputs = [f"[{label}in{i}]" for i in range(len(runs))]
        if not self.grouped_audio:
            return f"asplit={len(runs)}" + "".join(outputs)

        # atrim keeps PTS. Leave a second on either side of each group;
        # only the original per-run filters below decide the exact samples.
        step = 10
        groups = range(0, len(runs), step)
        buses = [f"[{label}bus{i}]" for i in groups]
        lines = [f"asplit@sf_{label}_root={len(buses)}" + "".join(buses)]
        for i, bus in zip(groups, buses):
            batch = outputs[i:i+step]
            start = fmt(max(0, runs[i][0] - 1))
            end = fmt(runs[i+len(batch)-1][1] + 1)
            lines.append(f"{bus}atrim@sf_{label}_{i}=start={start}:end={end},"
                         f"asplit@sf_{label}_{i}={len(batch)}" + "".join(batch))
        return ";\n".join(lines)

    def audio(self, index, label, gain, stream, clean=False):
        # Concatenate a precise sample count, padding minor codec/atempo tails.
        end = fmt(self.cuts[-1].end)
        runs = source_runs(self.cuts)
        delay = start_time(stream, self.cuts[-1].end)
        self.add(f"[{index}:a:0]asetpts=PTS-STARTPTS+{delay}/TB,aresample=48000:async=1:first_pts=0,"
                 f"aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={end},"
                 + self.audio_split(label, runs))
        # At 4x, a retained one-step (1/30 s at 48 kHz) run may
        # exhaust both atempo fragment windows before emitting any sample.
        # Limit extra zero-only context to eight genuinely short runs;
        # never read discarded source audio to fill that context.
        short_fast = {i for i, (begin, finish, rate, offset, stop) in enumerate(runs)
                      if rate == 4 and 0 < round(finish*48000)-round(begin*48000) <= 1600
                      and 0 < round(stop*48000)-round(offset*48000) <= 400}
        if len(short_fast) > 8:
            short_fast.clear()
        # A single atempo=0.5 can also flush no samples for a retained
        # source slice no longer than one 60 Hz step. Supply bounded,
        # zero-only tail context after trim, never neighboring source audio.
        short_slow = {i for i, (begin, finish, rate, offset, stop) in enumerate(runs)
                      if rate == .5 and 0 < round(finish*48000)-round(begin*48000) <= 800
                      and 0 < round(stop*48000)-round(offset*48000) <= 1600}
        if len(short_slow) > 8:
            short_slow.clear()
        # A short 1.5x retained diagnostic can exhaust the atempo flush,
        # leaving the existing output pad entirely silent. Admit only the
        # measured <=20 ms source class and <=640 output samples. The
        # context is zero-only, after the retained source trim; longer
        # fragments and more than eight effective runs keep the old path.
        short_mid = {i for i, (begin, finish, rate, offset, stop) in enumerate(runs)
                     if rate == 1.5 and 0 < round(finish*48000)-round(begin*48000) <= 960
                     and 0 < round(stop*48000)-round(offset*48000) <= 640}
        if len(short_mid) > 8:
            short_mid.clear()
        final = []
        for i, (begin, finish, rate, offset, stop) in enumerate(runs):
            samples = round(stop*48000) - round(offset*48000)
            if samples <= 0:
                self.add(f"[{label}in{i}]anullsink")
                continue
            context = (["apad=pad_len=9600"] if i in short_fast else
                       ["apad=pad_len=3200"] if i in short_slow or i in short_mid else [])
            parts = [f"atrim=start={fmt(begin)}:end={fmt(finish)}", "asetpts=PTS-STARTPTS",
                     *context, *tempo(rate), f"apad=whole_len={samples}", f"atrim=end_sample={samples}",
                     "asetpts=N/SR/TB"]
            self.add(f"[{label}in{i}]" + ",".join(parts) + f"[{label}o{i}]")
            final.append(f"[{label}o{i}]")
        if not final:
            raise ValueError("Audio edit is too short.")
        filters = av_enhance.mic_cleanup(round(self.duration * 48000)) if clean else ""
        self.add("".join(final) + f"concat=n={len(final)}:v=0:a=1,{filters}volume={fmt(gain)}[{label}]")
        return f"[{label}]"

    def mask(self, src, dest, w, h, corner):
        name = dest + ".pgm"
        art.mask(self.tmp/name, w, h, corner)
        self.add(f"[{src}]{self.graphic(name)}alphamerge[{dest}]")

    def overlay(self, base, src, dest, x, y, *, first_frame=0):
        gate = f":enable='gte(n,{first_frame})'" if first_frame else ""
        self.add(f"[{base}]{src}overlay=x='{x}':y='{y}':eval=frame{gate}[{dest}]")

    def pointer(self, style, records, motion, w, h, edge):
        visible = style.get("showCursor", True)
        clicks = style.get("showClicks", True)
        if not records or not (visible or clicks):
            return "content"
        scale = numeric(style.get("cursorScale", 1), "cursorScale", .1, 5)
        smoothing = numeric(style.get("cursorSmoothing", .45), "cursorSmoothing", 0, 1)
        if visible:
            pointer, halo, phase = cursor_tracks(records, self.cuts, motion, self.frames,
                                                 w, h, smoothing,
                                                 continuous_splits=not self.masks)
        else:
            halo, phase = click_tracks(records, self.cuts, motion, self.frames, w, h,
                                       continuous_splits=not self.masks)
            pointer = []
        def move(src, dst, graphic, track, dx, dy):
            x = path_expression([a - dx for a, _ in track])
            y = path_expression([b - dy for _, b in track])
            self.overlay(src, graphic, dst, x, y)
        base = "content"
        if clicks and any(x > -9000 for x, _ in halo):
            side = even(min(256, max(24, edge * .072 * scale)))
            art.rings(self.tmp/"ring.pam", side, style.get("clickColor", "#3CC8FF"))
            tile = path_expression(phase, offset=0, tol=.05)
            self.add(f"{self.graphic('ring.pam')}loop=loop=-1:size=1:start=0,"
                     f"settb=1/{self.fps},setpts=N,trim=end_frame={self.frames},"
                     f"crop={side}:{side}:'round({tile})*{side}':0[ring]")
            move(base, "glow", "[ring]", halo, side/2, side/2)
            base = "glow"
        if visible:
            size = even(min(256, max(12, edge * .036 * scale)))
            art.arrow(self.tmp/"arrow.pam", size)
            move(base, "mouse", self.graphic("arrow.pam"), pointer, size*3/32, size*2/32)
            base = "mouse"
        return base

    def compose(self, assets, streams, style, zooms, subtitles, w, h, gif):
        edge = min(w, h)
        bg = style.get("background", "#19253D")
        visuals.validate_style(style)
        border = numeric(style.get("borderWidth", 0), "borderWidth", 0, 64)
        pad = numeric(style.get("padding", .08), "padding", 0, .45)
        radius = numeric(style.get("cornerRadius", 16), "cornerRadius", 0, 4096)
        source = streams["screen"]["video"]
        sx, sy = source["width"], source["height"]
        ratio = min(w / sx, h / sy) * (1 - 2*pad)
        sw, sh = even(sx*ratio), even(sy*ratio)
        # Keep caption admission narrower than the previous screen grids:
        # no border/rounded/backdrop composition and exact aspect agreement.
        # Use the already validated geometry, not an approximate aspect test.
        self.captioned_emitted_speed_grid = (
            self.captioned_emitted_speed_grid and not border and not pad and not radius and
            sx*h == sy*w and sw == w and sh == h)
        # Validate the actual geometric canvas before enabling only the
        # new HEVC30 branch. Existing H.264 and caption guards are unchanged.
        self.hevc_unity_grid = (
            self.hevc_unity_grid and not border and not pad and not radius and
            sx*h == sy*w and sw == w and sh == h)
        # Drafts only: require a verified decoder entry or read sequentially.
        # The audio decoder always stays on the sequential timeline.
        have_audio = "mic" in assets or "audio" in streams["screen"]
        fast_audio_drafts = os.environ.get("STILLFRAME_FAST_DRAFT_AUDIO", "1") == "1"
        # The camera decoder also stays on its independent sequential timeline.
        allow_camera = "camera" not in assets or os.environ.get("STILLFRAME_FAST_DRAFT_CAMERA", "1") == "1"
        if (self.allow_seek and os.environ.get("STILLFRAME_FAST_DRAFT", "1") == "1" and self.draft and
                not self.masks and allow_camera and (not have_audio or fast_audio_drafts) and
                source.get("codec_name") == "h264" and
                source.get("start_time") == "0.000000" and
                assets["screen"].suffix.lower() in {".mp4", ".mov"} and
                draft_seek.eligible_cut_pattern(
                    draft_seek_cut_count(self.cuts, self.fps, assets, style, zooms, subtitles),
                    self.cuts[0].start, source) and
                mask_source_upright(source)):
            seek = math.floor(self.cuts[0].start)-4
            if draft_seek.verified(binary, assets["screen"], seek):
                self.seek_seconds = seek
        preview_draft = (self.draft and self.allow_seek and
                         assets["screen"].suffix.lower() in {".mp4", ".mov"})
        threads = draft_decoder_threads(source, preview_draft=preview_draft, has_masks=bool(self.masks))
        index = self.input(assets["screen"], seek=self.seek_seconds, decoder_threads=threads)
        self.video(index, "screen", source, style)
        motion = Motion(self.cuts, zooms, self.fps)
        if any(m.tracking for m in self.masks):
            source_layer = tracked.output_guard(self, "screen", sx, sy)
        else:
            source_layer = visuals.apply(self, "screen", style, sx, sy)
        transform = motion.filter(sw, sh)
        if self.draft:
            # Do not convert every 4K source pixel to 4:4:4 for a small
            # preview. Masks are already baked in at full source resolution.
            if len(motion.starts) > 1 and sx > 2*sw and sy > 2*sh:
                transform = f"scale={sw*2}:{sh*2}:flags=fast_bilinear," + transform
            elif len(motion.starts) == 1:
                transform = f"scale={sw}:{sh}:flags=fast_bilinear"
        self.add(f"[{source_layer}]{transform},setsar=1[content]")
        show_camera = "camera" in assets and style.get("showCamera", True)
        needs_events = (style.get("showCursor", True) or style.get("showClicks", True)
                        or (show_camera and style.get("cameraAvoidClicks", False)))
        # Stored pointer recordings can be large. Auto zooms come from the
        # project; only visible pointer effects or camera avoidance use raw events.
        rec = events(assets["events"]) if "events" in assets and needs_events else []
        face = self.pointer(style, rec, motion, sw, sh, edge)
        if border:
            paint = style.get("borderColor", "#FFFFFF")[1:]
            art.outline(self.tmp/"stroke.pgm", sw, sh, radius, border)
            self.add(f"color=c=0x{paint}:s={sw}x{sh}:r={self.fps},trim=end_frame=1[ink]")
            self.add(f"[ink]{self.graphic('stroke.pgm')}alphamerge[stroke]")
            self.overlay(face, "[stroke]", "outlined", 0, 0)
            face = "outlined"
        if radius:
            self.mask(face, "rounded", sw, sh, radius)
            face = "rounded"
        if not radius and sw == w and sh == h:
            base = face
        else:
            art.backdrop(self.tmp/"base.ppm", bg, w, h, sw, sh, radius,
                         style.get("backgroundGradient"), style.get("shadow", True))
            self.add(f"{self.graphic('base.ppm')}scale={w}:{h}:flags=bicubic,setsar=1,"
                     f"format=yuv420p,loop=loop=-1:size=1:start=0,settb=1/{self.fps},"
                     f"setpts=N,trim=end_frame={self.frames}[canvas]")
            self.overlay("canvas", "[" + face + "]", "framed", (w-sw)//2, (h-sh)//2)
            base = "framed"
        if show_camera:
            self.video(self.input(assets["camera"]), "cam", streams["camera"]["video"])
            side = even(edge * numeric(style.get("cameraScale", .23), "cameraScale", .05, 1))
            flip = ",hflip" if style.get("mirrorCamera", True) else ""
            self.add(f"[cam]scale={side}:{side}:force_original_aspect_ratio=increase,"
                     f"crop={side}:{side},setsar=1{flip}[camSquare]")
            first = first_camera_frame(assets["camera"], streams["camera"]["video"], self.cuts, self.fps, self.frames)
            base = av_enhance.composite_camera(self, base, style, rec, motion, w, h, sw, sh, side, first)
        # Video/zoom and the canvas or other overlay branches above retain
        # the same zero-based PTS grid at self.fps. Pass it only to burn-in;
        # audio and the standalone SRT keep their original clocks.
        if subtitles and art.captions(self.tmp/"text.ass", subtitles, self.cuts,
                                      w, h, self.fps, self.frames):
            self.add(f"[{base}]ass=filename=text.ass[captioned]")
            base = "captioned"
        if gif:
            self.add(f"[{base}]format=rgb24,split=2[c1][c2]")
            self.add("[c1]palettegen=stats_mode=single[palette]")
            self.add("[c2][palette]paletteuse=new=1:dither=bayer:bayer_scale=4[out]")
            return False
        self.add(f"[{base}]format=yuv420p[out]")
        self.grouped_audio = self.use_audio_groups(streams, style)
        mix = []
        for kind, volume in (("screen", "systemVolume"), ("mic", "micVolume")):
            gain = numeric(style.get(volume, 1), volume, 0, 2)
            if gain and "audio" in streams.get(kind, {}):
                # A second demuxer reads all audio packets but doesn't decode unused video.
                # The first input's input-side seek is applied only to screen video.
                idx = index if kind == "screen" and not self.seek_seconds else self.input(assets[kind])
                clean = kind == "mic" and av_enhance.enabled(style, "micNoiseReduction")
                mix.append(self.audio(idx, "a" + kind, gain, streams[kind]["audio"], clean))
        if mix:
            master = av_enhance.master_filter(style, self.duration)
            self.add("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,{master}[audio]")
        return bool(mix)


# CRF scales are encoder-specific. Keep the original H.264 encoding for
# balanced, the default for existing projects and callers.
MP4_PRESETS = {
    "draft":    ("superfast", {"h264": 26, "hevc": 30}),
    "balanced": ("veryfast",  {"h264": 17, "hevc": 22}),
    "high":     ("medium",    {"h264": 13, "hevc": 17}),
}


def mp4_options(ffmpeg, quality, codec):
    preset, rates = MP4_PRESETS[quality]
    args = ["-c:v", {"h264": "libx264", "hevc": "libx265"}[codec],
            "-preset", preset, "-crf", str(rates[codec]),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-threads", "4"]
    if codec == "hevc":
        available = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-encoders"],
                                   capture_output=True, timeout=15)
        if available.returncode or not re.search(rb"\s+libx265\s+", available.stdout):
            raise ValueError("HEVC requires FFmpeg with libx265. Install ffmpeg-full "
                             "or explicitly choose H.264 for this export.")
        # Use Apple's preferred sample entry and bound x265's own worker pool.
        args += ["-tag:v", "hvc1", "-x265-params", "pools=4:frame-threads=2:log-level=error"]
    return args


STORAGE_MESSAGE = "Not enough storage to render. Free some space and try again."
# Only explicit output operations count. A decoder diagnostic, an input name
# containing the same words or the process exit status alone is not proof.
_WRITE_ERROR = re.compile(
    rb"\[(out#0/[a-zA-Z0-9_]+|[av]ost#0:\d+/[a-zA-Z0-9_]+) @ 0x[0-9a-fA-F]+\] "
    rb"(.+): (No space left on device|Dis[ck] quota exceeded)")


def output_storage_errno(line, dest):
    match = _WRITE_ERROR.fullmatch(line.strip())
    if not match:
        return None
    source, action, reason = match.groups()
    if source.startswith(b"out#"):
        if action not in (b"Could not write header", b"Could not write header (incorrect codec parameters ?)",
                          b"Error writing trailer", b"Error closing file", b"Error muxing a packet",
                          b"Error opening output " + os.fsencode(dest)):
            return None
    elif action != b"Error submitting a packet to the muxer":
        return None
    return errno.ENOSPC if reason == b"No space left on device" else errno.EDQUOT


def storage_full(error):
    return isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT)


class UnverifiedDraft(ValueError):
    """Only a failed draft filter or invalid media is eligible for an audio retry."""


_GROUP_ERROR = re.compile(rb"\[a(?:split|trim)@sf_(?:ascreen|amic)_(?:root|\d+) @ 0x[0-9a-fA-F]+\] ")


def drain_encoder(proc, frames, dest, *, grouped_audio=False):
    # Keep stderr off the output disk: when the volume is full a log file
    # there can silently lose the only diagnostic. Drain both pipes together.
    tail, storage = b"", None
    group_error = False
    partial = {}
    with selectors.DefaultSelector() as pipes:
        pipes.register(proc.stderr, selectors.EVENT_READ)
        if proc.stdout is not None:
            pipes.register(proc.stdout, selectors.EVENT_READ)
        while pipes.get_map():
            for key, _ in pipes.select():
                block = os.read(key.fd, 8192)
                if not block:
                    pipes.unregister(key.fd)
                if key.fileobj is proc.stderr:
                    tail = (tail + block)[-2500:]
                lines = (partial.get(key.fd, b"") + (block or b"\n")).split(b"\n")
                fragment = lines.pop()
                # Discard overlong records up to the next newline, not just
                # their prefix: a tail inside a filename is not a new record.
                partial[key.fd] = fragment if len(fragment) <= 4096 else b"\x00"
                for line in lines:
                    if key.fileobj is proc.stderr:
                        storage = storage or output_storage_errno(line, dest)
                        if grouped_audio and _GROUP_ERROR.match(line):
                            group_error = True
                    elif line.startswith(b"frame="):
                        count = line[6:].strip()
                        if len(count) <= 12 and count.isdigit():
                            fraction = min(.999, int(count) / frames)
                            print(json.dumps({"progress": round(fraction, 4)}), flush=True)
    # A filter diagnostic can precede a dump of the entire graph, well
    # outside the retained tail. Storage failures and signals take priority.
    if group_error and not storage and proc.wait() > 0:
        raise UnverifiedDraft("Draft audio filter failed.")
    return tail, storage


def encode(graph, audio, gif, dest, progress, *, quality="balanced", codec="h264"):
    (graph.tmp/"graph.txt").write_text(";\n".join(graph.lines), encoding="utf8")
    args = [binary("ffmpeg"), "-nostdin", "-loglevel", "error", "-y", "-filter_complex_threads", "4"]
    if progress:
        args += ["-progress", "pipe:1", "-nostats"]
    if graph.seek_seconds:
        args += ["-copyts", "-xerror"]
    args += graph.inputs + ["-/filter_complex", "graph.txt", "-map", "[out]"]
    if audio:
        args += ["-map", "[audio]", "-c:a", "aac", "-b:a", "192k"]
    else:
        args += ["-an"]
    if gif:
        delay = max(1, round(100 / graph.fps))
        if graph.fps == 15:
            # GIF packet timestamps are centiseconds. Match the final
            # hold to the same rounded grid as the earlier packet starts.
            # Only the default 15 fps GIF path changes; never change the
            # sample count, previous packet timestamps or other encoders.
            delay = (round(Fraction(graph.frames * 100, 15)) -
                     round(Fraction((graph.frames - 1) * 100, 15)))
        args += ["-loop", "0", "-final_delay", str(delay)]
    else:
        args += mp4_options(args[0], quality, codec)
    args += ["-r", str(graph.fps), "-fps_mode", "cfr", "-map_metadata", "-1", "-t", fmt(graph.frames/graph.fps), str(dest)]
    with subprocess.Popen(args, cwd=graph.tmp, stderr=subprocess.PIPE,
                          stdout=subprocess.PIPE if progress else subprocess.DEVNULL) as proc:
        try:
            tail, storage = drain_encoder(proc, graph.frames, dest, grouped_audio=graph.grouped_audio)
            code = proc.wait()
            if code in (-signal.SIGTERM, -signal.SIGINT):
                raise KeyboardInterrupt
            if code:
                if storage:
                    raise OSError(storage, STORAGE_MESSAGE)
                why = tail.decode(errors="replace")
                if "No such filter" in why and "ass" in why:
                    why = "Captions require FFmpeg with libass (brew install ffmpeg-full)."
                # This exact generated staging filename is deleted on failure
                # and is not the user's output destination. Keep the cause and
                # any other source/encoder diagnostics, after classification.
                why = why.replace(str(dest), "[temporary output]")
                raise ValueError("FFmpeg failed: " + why.strip())
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            raise


def publish_output(dest, out):
    try:
        dest.chmod(0o600)
        os.replace(dest, out)
    except OSError as error:
        if storage_full(error):
            raise
        # A Python filesystem error identifies both absolute paths. Report
        # what to fix, not private project folders or renderer temp names.
        if error.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
            message = "Cannot write the output. Check the project folder permissions and try again."
        elif error.errno in (errno.EISDIR, errno.ENOTDIR, errno.EEXIST, errno.ENOTEMPTY):
            message = "A folder or file blocks the output. Check the project folder and try again."
        else:
            message = "Cannot save the finished media. Check the project folder and try again."
        raise ValueError(message) from None


def render(args):
    project = args.project.resolve()
    out = args.output.absolute()
    suffix = out.suffix.lower()
    if suffix not in (".mp4", ".gif"):
        raise ValueError("Output name must end in .mp4 or .gif.")
    gif = suffix == ".gif"
    p = json.loads(project.read_text(encoding="utf8"))
    if not isinstance(p, dict) or not isinstance(p.get("style", {}), dict):
        raise ValueError("Invalid project/style.")
    style = p.get("style", {})
    omitted_camera = omit_missing_camera(project.parent, p, style)
    omitted_mic = omit_missing_muted_mic(project.parent, p, style)
    assets = {k: asset(project.parent, p[k]) for k in ("screen", "mic", "camera", "events")
              if (k == "screen" or p.get(k) is not None)
              and not (k == "camera" and omitted_camera is not None)
              and not (k == "mic" and omitted_mic is not None)}
    output_path = out.resolve()
    if output_path in [project, omitted_camera, omitted_mic, *assets.values()] or out.is_symlink():
        raise ValueError("Cannot replace an original asset or symlink.")
    streams = {}
    for kind in ("screen", "camera", "mic"):
        if kind not in assets:
            continue
        streams[kind], raw_duration = probe(assets[kind])
        expected = "audio" if kind == "mic" else "video"
        if expected not in streams[kind]:
            raise ValueError(f"{kind} has no {expected} stream.")
        if kind == "screen":
            seconds = float(raw_duration or 0)
    duration = numeric(p.get("duration", seconds), "duration", .0001, max(.5, seconds+2))
    cuts, zooms, subtitles = edits(p, duration)
    source = streams["screen"]["video"]
    if p.get("masks") and not mask_source_upright(source):
        raise ValueError("Masked output requires upright source pixels. Normalize the rotated or mirrored recording, then reselect its masks.")
    w, h = dimensions(style, source["width"], source["height"], args, gif)
    fps = args.fps if args.fps is not None else (15 if gif else 30)
    if not 1 <= fps <= 60:
        raise ValueError("FPS must be 1–60.")
    out.parent.mkdir(parents=True, exist_ok=True)
    for allow_seek in (True, False):
        with tempfile.TemporaryDirectory(prefix=".stillframe-", dir=out.parent) as tmp:
            graph = Graph(Path(tmp), fps, cuts)
            # Do not extend the fast-path scope when a muted input is absent.
            graph.allow_seek = allow_seek and omitted_mic is None and getattr(args, "preview_job", False)
            graph.draft = not gif and getattr(args, "quality", None) == "draft"
            graph.masks = visuals.parse_masks(spans(p.get("masks", []), duration))
            # The existing Draft grid restores timestamps after the source
            # has already been projected to 60 Hz. The same lattice applies
            # to a plain Natural manual export, regardless of MP4 quality.
            grade = style.get("effect", "none")
            plain_preview = graph.allow_seek and graph.draft and grade in ("none", "mono", "warm")
            plain_manual = not gif and not getattr(args, "preview_job", False) and grade == "none"
            # The Natural pointer compositor samples its own edited output
            # clock after the screen grid. Restore that screen grid even when
            # the two explicit pointer controls enable an overlay. Retain the
            # prior inactive-event gate for other existing preview grades.
            plain_events = (
                style.get("showCursor") is False and style.get("showClicks") is False
            ) or (
                grade == "none" and type(style.get("showCursor")) is bool and
                type(style.get("showClicks")) is bool
            )
            plain_assets = set(assets) == {"screen"} or (
                set(assets) == {"screen", "events"} and plain_events)
            graph.plain_grid = (
                (plain_preview or plain_manual) and fps == 30 and args.codec == "h264" and
                not graph.masks and not zooms and not subtitles and
                omitted_camera is None and omitted_mic is None and plain_assets and
                assets["screen"].suffix.lower() in {".mp4", ".mov"} and source.get("codec_name") == "h264" and
                source.get("start_pts") == 0 and source.get("start_time") == "0.000000" and
                mask_source_upright(source))
            # Separate manual-only screen HEVC30 output path. Metadata
            # constrains the origin/rate, not the input's physical cadence:
            # video() still projects actual input timestamps before cuts.
            graph.hevc_unity_grid = (
                plain_manual and not graph.draft and fps == 30 and args.codec == "hevc" and
                not graph.masks and not zooms and not subtitles and
                omitted_camera is None and omitted_mic is None and
                set(assets) == {"screen"} and
                style.get("showCursor") is False and style.get("showClicks") is False and
                source.get("start_pts") == 0 and source.get("start_time") == "0.000000" and
                projected_camera_clock(assets["screen"], source))
            # Narrow Natural webcam counterpart to the existing 30 fps
            # screen lattice. Both tracks are independently projected first.
            # No new source scan; nominal rate is a guard, not a CFR claim.
            graph.camera_grid = (
                (plain_preview or plain_manual) and grade == "none" and
                fps == 30 and args.codec == "h264" and not graph.masks and
                not zooms and not subtitles and omitted_camera is None and omitted_mic is None and
                set(assets) in ({"screen", "camera"}, {"screen", "camera", "events"}) and
                style.get("showCamera") is True and style.get("showCursor") is False and
                style.get("showClicks") is False and style.get("cameraAvoidClicks") is False and
                source.get("start_pts") == 0 and source.get("start_time") == "0.000000" and
                projected_camera_clock(assets["screen"], source) and
                projected_camera_clock(assets["camera"], streams["camera"]["video"]))
            # Keep the new one-trim restoration narrower than the existing
            # multi-run route. A nominal 60 Hz H.264 source (not a CFR
            # assertion) is projected before the existing trim selection.
            graph.single_grid = (
                grade == "none" and (graph.plain_grid or graph.camera_grid) and
                ("events" not in assets or
                 (style.get("showCursor") is False and style.get("showClicks") is False)) and
                projected_camera_clock(assets["screen"], source))
            # Mixed 1×/2×/0.5× screen-only 60 fps Natural H.264. The
            # fps filter above projects real input PTS, including irregular
            # source timestamps, before transforming the edited clock.
            # Inactive event metadata does not affect these pictures.
            speed_assets = (set(assets) == {"screen"} or
                            (set(assets) == {"screen", "events"} and
                             style.get("showCursor") is False and
                             style.get("showClicks") is False))
            graph.speed_grid = (
                (plain_manual or (getattr(args, "preview_job", False) and graph.draft)) and
                grade == "none" and fps == 60 and args.codec == "h264" and
                not graph.masks and not zooms and not subtitles and
                omitted_camera is None and omitted_mic is None and speed_assets and
                source.get("start_pts") == 0 and source.get("start_time") == "0.000000" and
                projected_camera_clock(assets["screen"], source))
            # The emitted-offset 2x exception is strictly screen-only;
            # preserve the legacy gate even with inactive pointer events.
            graph.emitted_speed_grid = graph.speed_grid and set(assets) == {"screen"}
            # A distinct caption-only admission; compose additionally checks
            # the actual plain canvas geometry, and video checks exact cuts
            # and no input seek. Do not broaden any previous guard.
            graph.captioned_emitted_speed_grid = (
                (plain_manual or (getattr(args, "preview_job", False) and graph.draft)) and
                grade == "none" and fps == 60 and args.codec == "h264" and
                not graph.masks and not zooms and bool(subtitles) and
                omitted_camera is None and omitted_mic is None and set(assets) == {"screen"} and
                source.get("start_pts") == 0 and source.get("start_time") == "0.000000" and
                projected_camera_clock(assets["screen"], source))
            # The 4x lattice is strictly screen-only, including no
            # inactive pointer event asset. Its exact offset gate is intact.
            graph.four_grid = graph.speed_grid and set(assets) == {"screen"}
            audio = graph.compose(assets, streams, style, zooms, subtitles, w, h, gif)
            dest = Path(tmp)/("output" + suffix)
            try:
                # Do not publish progress from an attempt that may be discarded.
                fast = graph.seek_seconds or graph.grouped_audio
                encode(graph, audio, gif, dest, args.progress and not fast,
                       quality=args.quality, codec=args.codec)
                actual, duration = probe(dest)
                expected_codec = "gif" if gif else args.codec
                if (actual.get("video", {}).get("width") != w or actual["video"]["height"] != h or
                        actual["video"].get("codec_name") != expected_codec or
                        bool("audio" in actual) != audio or not dest.stat().st_size):
                    raise UnverifiedDraft("Output did not pass media validation.")
                if fast and (
                        str(actual["video"].get("nb_frames")) != str(graph.frames) or
                        not math.isclose(float(duration or 0), graph.frames/fps, abs_tol=.002)):
                    raise UnverifiedDraft("Fast draft did not contain the entire requested interval.")
                if fast and audio:
                    expected = min(Fraction(graph.frames, fps), Fraction(round(graph.duration*48000),48000))
                    if not fast_draft_audio_valid(actual["audio"], expected):
                        raise UnverifiedDraft("Fast draft returned an incomplete audio interval.")
            except (ValueError, OSError, subprocess.TimeoutExpired) as error:
                retry_audio = graph.grouped_audio and isinstance(error, UnverifiedDraft)
                if storage_full(error) or not (graph.seek_seconds or retry_audio):
                    raise
                # Leave this attempt's temp directory before rebuilding from zero.
                continue
            publish_output(dest, out)
            return {"output": str(out), "width": w, "height": h, "fps": fps,
                    "codec": expected_codec, "quality": None if gif else args.quality,
                    "duration": float(duration or graph.duration), "frames": graph.frames, "audio": audio}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--fps", type=int)
    parser.add_argument("--quality", choices=tuple(MP4_PRESETS), default="balanced",
                        help="MP4 compression profile (default: balanced). Ignored for GIF.")
    parser.add_argument("--codec", choices=("h264", "hevc"), default="h264",
                        help="MP4 video codec (default: h264). HEVC needs libx265. Ignored for GIF.")
    parser.add_argument("--progress", action="store_true", help="Print progress JSON lines before the result.")
    parser.add_argument("--preview-job", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    action = "Preview" if args.preview_job else "Export"
    def cancel(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, cancel)
    try:
        print(json.dumps(render(args)))
        return 0
    except KeyboardInterrupt:
        print(f"{action} cancelled.", file=sys.stderr)
        return 130
    except (OSError, ValueError, KeyError, TypeError, OverflowError, subprocess.SubprocessError) as e:
        if storage_full(e):
            print(STORAGE_MESSAGE, file=sys.stderr)
        else:
            print(f"{action} failed:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
