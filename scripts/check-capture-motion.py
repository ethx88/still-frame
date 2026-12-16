#!/usr/bin/env python3
"""Read saved screen packet timestamps without rendering or changing the recording."""

import argparse
from fractions import Fraction
import json
from math import ceil
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


class DiagnosticError(Exception):
    pass


def seconds_arg(text):
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,6})?", text):
        raise argparse.ArgumentTypeError("Use nonnegative seconds with up to 6 decimal places.")
    return Fraction(text)


def local_file(folder, name, *, required=False):
    p = folder / name
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise DiagnosticError(f"{name} must be a regular file inside the recording folder.")
    if p.is_file():
        return p
    if required:
        raise DiagnosticError("The recording folder must contain the original screen.mov.")
    return None


def find_probe():
    setting = os.environ.get("STILLFRAME_FFPROBE")
    names = [setting] if setting else [
        "/opt/homebrew/opt/ffmpeg-full/bin/ffprobe",
        "/usr/local/opt/ffmpeg-full/bin/ffprobe",
        "ffprobe",
    ]
    for name in names:
        if program := shutil.which(name):
            return program
    raise DiagnosticError("FFprobe is unavailable. Use the FFmpeg toolchain installed for Stillframe.")


def streams(ffprobe, file, screen_only=False):
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0", "-show_entries",
            "stream=codec_name,codec_type,has_b_frames,time_base,start_pts,duration_ts,sample_rate,channels",
            *(["-select_streams", "v"] if screen_only else []), "-of", "json", "-i", file]
    try:
        result = subprocess.run(args, capture_output=True, check=True, timeout=20)
        doc = json.loads(result.stdout)
        rows = doc["streams"]
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise ValueError
        return rows
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        raise DiagnosticError(f"Cannot read stream metadata from {file.name}.") from None


def time_base(row):
    val = row.get("time_base", "")
    if not isinstance(val, str) or not re.fullmatch(r"[1-9][0-9]{0,9}/[1-9][0-9]{0,9}", val):
        raise ValueError("Invalid time base.")
    return Fraction(val)


def ticks(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,19}", value):
        return int(value)
    raise ValueError("Invalid timestamp.")


def audio_summary(rows, screen_start):
    audio = [r for r in rows if r.get("codec_type") == "audio"]
    if not audio:
        return {"state": "absent"}
    if len(audio) != 1:
        return {"state": "ambiguous"}
    r = audio[0]
    out = {"state": "present"}
    try:
        base = time_base(r)
        starts = ticks(r["start_pts"]) * base
        duration = ticks(r["duration_ts"]) * base
        if duration <= 0:
            raise ValueError
        out["containerPresentedDurationSeconds"] = round(float(duration), 6)
        if screen_start is not None:
            out["containerStartOffsetFromScreenMs"] = round(float((starts-screen_start)*1000), 3)
    except (KeyError, ValueError):
        pass
    for key, dest in [("sample_rate", "sampleRate"), ("channels", "channels")]:
        try:
            value = ticks(r[key])
            if value > 0:
                out[dest] = value
        except (KeyError, ValueError):
            pass
    return out


class Window:
    """O(1) accumulator on the track's integer packet PTS lattice."""

    def __init__(self, base, fps, lo, hi):
        self.base, self.fps, self.lo, self.hi = base, fps, lo, hi
        self.lo_ticks = ceil(lo / base)
        self.hi_ticks = None if hi is None else ceil(hi / base)
        self.samples = self.long = self.largest = 0
        self.first = self.last = self.worst_at = None
        self.scaled_threshold = 3 * base.denominator
        self.interval_scale = 2 * base.numerator * fps

    def add(self, relative):
        # Both endpoints of an interval must be in [lo, hi).
        if relative < self.lo_ticks or (self.hi_ticks is not None and relative >= self.hi_ticks):
            return
        if self.first is None:
            self.first = relative
        self.samples += 1
        if self.last is not None:
            gap = relative-self.last
            if gap*self.interval_scale > self.scaled_threshold:
                self.long += 1
            if gap > self.largest:
                self.largest, self.worst_at = gap, self.last
        self.last = relative

    def as_dict(self):
        intervals = max(0, self.samples-1)
        status = "too_few_samples" if not intervals else ("long_intervals" if self.long else "none_in_window")
        def sec(t):
            return round(float(t*self.base), 6) if t is not None else None
        return {
            "windowState": status,
            "windowStartSeconds": round(float(self.lo), 6),
            "windowEndSecondsExclusive": round(float(self.hi), 6) if self.hi is not None else None,
            "firstIncludedScreenSeconds": sec(self.first),
            "lastIncludedScreenSeconds": sec(self.last),
            "samples": self.samples,
            "intervals": intervals,
            "longIntervals": self.long,
            "meanIntervalMs": round(float((self.last-self.first)*self.base*1000/intervals), 6) if intervals else None,
            "worstIntervalMs": round(float(self.largest*self.base*1000), 6) if intervals else None,
            "worstStartsAtScreenSeconds": sec(self.worst_at),
        }


def cadence(lines, base, fps, lo, hi, static, source_time=False):
    windows = [Window(base, fps, lo, hi)]
    if static:
        windows.append(Window(base, fps, *static))
    first = previous = None
    for line in lines:
        field = line.strip().split("|", 1)[0]
        if not field.startswith("pts="):
            raise DiagnosticError("A video packet has no usable presentation timestamp.")
        try:
            value = ticks(field[4:])
        except ValueError:
            raise DiagnosticError("A video packet has no usable presentation timestamp.") from None
        if previous is not None and value <= previous:
            raise DiagnosticError("Screen timestamps are not strictly increasing in packet order.")
        previous = value
        if first is None:
            if source_time and value != 0:
                raise DiagnosticError("The original video does not start on the Source clock.")
            first = value
        relative = value-first
        for window in windows:
            window.add(relative)
    if first is None:
        raise DiagnosticError("No video packets could be measured.")
    return {
        "basis": "original_screen_video_packet_pts",
        "requestedFps": fps,
        "sourceTimeBase": str(base),
        "longIntervalThresholdMs": round(1500/fps, 3),
        "measuredWindow": windows[0].as_dict(),
        "operatorLabeledStaticReference": windows[1].as_dict() if static else None,
    }


def read_cadence(ffprobe, file, base, fps, lo, hi, static, source_time=False):
    args = [ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0", "-select_streams", "v:0",
            "-show_packets", "-show_entries", "packet=pts", "-of", "compact=p=0:nk=0",
            *(["-read_intervals", f"%{float(hi):.6f}"] if source_time else []), "-i", file]
    try:
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, encoding="ascii", errors="replace") as proc:
            try:
                result = cadence(proc.stdout, base, fps, lo, hi, static, source_time)
            except BaseException:
                proc.kill()
                raise
            if proc.wait() != 0:
                raise DiagnosticError("Cannot read complete screen packet timestamps.")
        return result
    except OSError:
        raise DiagnosticError("Cannot run FFprobe on the local recording.") from None


def diagnose(folder, fps, lo, hi, static, source_time=False):
    if not folder.is_dir():
        raise DiagnosticError("Choose a local folder containing a completed recording.")
    file = local_file(folder, "screen.mov", required=True)
    ffprobe = find_probe()
    rows = streams(ffprobe, file, source_time)
    video = [r for r in rows if r.get("codec_type") == "video"]
    if len(video) != 1 or video[0].get("codec_name") != "h264" or video[0].get("has_b_frames") != 0:
        raise DiagnosticError("Expected one H.264 screen track without frame reordering, as written by Capture.")
    try:
        base = time_base(video[0])
        if source_time and ticks(video[0].get("start_pts")) != 0:
            raise ValueError
    except ValueError:
        raise DiagnosticError("The screen track has no usable timestamp clock.") from None
    data = read_cadence(ffprobe, file, base, fps, lo, hi, static, source_time)
    if source_time:
        return data
    try:
        screen_start = ticks(video[0]["start_pts"])*base
    except (ValueError, KeyError):
        screen_start = None
    data["systemAudio"] = audio_summary(rows, screen_start)
    try:
        mic = local_file(folder, "mic.m4a")
        data["micAudio"] = {"state": "absent"} if mic is None else audio_summary(streams(ffprobe, mic), screen_start)
    except DiagnosticError:
        data["micAudio"] = {"state": "unreadable"}
    data["limits"] = [
        "Long intervals do not prove dropped frames: static screens can legitimately have fewer updates.",
        "The optional static reference is user-labeled, not image-detected, and stays separate from the measured window.",
        "Measure a slice with deliberate motion. This is not a Draft/export or live performance measurement.",
        "Audio fields describe container track starts, not physical A/V sync, audio continuity or recognition.",
    ]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Recording folder containing the original screen.mov.")
    parser.add_argument("--fps", type=int, required=True, choices=(30, 60), help="The recording's selected target.")
    parser.add_argument("--start", type=seconds_arg, default=Fraction(0), help="Motion-window start, relative to first screen PTS.")
    parser.add_argument("--end", type=seconds_arg, help="Exclusive motion-window end, same clock.")
    parser.add_argument("--static", type=seconds_arg, nargs=2, metavar=("START", "END"),
                        help="Optional manually labeled static reference, separate from the motion interval.")
    parser.add_argument("--source-window", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.end is not None and args.end <= args.start:
        parser.error("The window end must be after its start.")
    if args.source_window and (args.end is None or args.end-args.start > 30 or args.static):
        parser.error("Motion checks require one Source window of at most 30 seconds.")
    if args.static:
        start, end = args.static
        if end <= start or not (end <= args.start or (args.end is not None and args.end <= start)):
            parser.error("The static reference must be positive length and disjoint from the measured window.")
    try:
        print(json.dumps(diagnose(args.folder.absolute(), args.fps, args.start, args.end, args.static, args.source_window), indent=2))
    except DiagnosticError as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
