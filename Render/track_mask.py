#!/usr/bin/env python3
"""Track a fixed-size selection in a local Stillframe recording, without saving image samples.

The renderer consumes *source* seconds at 60 Hz. A match is accepted only against
the user's original reference. A flat/ambiguous reference, occlusion, unreliable
match or implausible jump yields explicit lost spans, not a guessed position.
The result still requires visual review before sharing a sensitive recording.
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from render import binary, mask_source_upright, probe

FPS = 60
MAX_SECONDS = 99


def load_engine():
    global cv2, np
    # Keep background tracking local and leave CPU capacity for the editor.
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    try:
        import cv2
        import numpy as np
    except (ImportError, OSError):
        raise ValueError("Auto-track needs OpenCV and NumPy. Install opencv-python-headless "
                         "and numpy in Stillframe's Python environment.") from None
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)


def validate(mask):
    def read(key, fallback=None):
        value = mask.get(key, fallback)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"Invalid mask {key}.")
        return float(value)

    if not isinstance(mask, dict):
        raise ValueError("Expected a mask object.")
    start, end = read("start"), read("end")
    anchor = read("anchor", start)
    if not 0 <= start <= anchor < end or end-start > MAX_SECONDS:
        raise ValueError("Choose a reference inside a mask lasting at most 99 seconds.")
    x, y, w, h = (read(k) for k in ("x", "y", "width", "height"))
    if not (0 <= x < 1 and 0 <= y < 1 and x < x+w <= 1+1e-9 and y < y+h <= 1+1e-9):
        raise ValueError("Select a positive rectangle inside the source video.")
    return start, end, anchor, (x, y, w, h)


def frames(source, first, stop, width, height, delay):
    # Match Graph.video's 60 Hz clock, including variable-rate and late-start
    # sources. Never use a nominal input FPS, nor seek to an arbitrary keyframe.
    filters = (f"setpts=PTS-STARTPTS+{delay:.9f}/TB,tpad=stop_mode=clone:stop=1,"
               f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop_duration=2,"
               f"trim=start_frame={first}:end_frame={stop},"
               f"scale={width}:{height}:flags=area,format=gray")
    cmd = [binary("ffmpeg"), "-v", "error", "-xerror", "-nostdin", "-threads", "2",
           "-filter_threads", "2", "-protocol_whitelist", "file", "-i", str(source),
           "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", filters,
           "-frames:v", str(stop-first), "-fps_mode", "passthrough",
           "-c:v", "rawvideo", "-threads:v", "1", "-f", "rawvideo", "pipe:1"]
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        try:
            for _ in range(stop-first):
                data = process.stdout.read(width * height)
                if len(data) != width * height:
                    raise ValueError("The tracker could not decode the entire selected interval.")
                yield data
            if process.wait(timeout=20):
                raise ValueError("FFmpeg could not finish reading this recording.")
        finally:
            if process.poll() is None:
                process.kill()


class Matcher:
    """Immutable anchor, global ambiguity test, local contrast and residual checks."""

    def __init__(self, data, rect, width, height):
        self.width, self.height = width, height
        self.rect = rect
        x, y, w, h = rect
        x1, y1 = round(width*x), round(height*y)
        x2, y2 = round(width*(x+w)), round(height*(y+h))
        self.valid = False
        if min(x2-x1, y2-y1) < 8:
            return
        # Ignore one pixel at the edge so averaging doesn't mix in a moving background.
        self.left, self.top = x1+1, y1+1
        self.ref = self.image(data)[y1+1:y2-1, x1+1:x2-1].copy()
        rh, rw = self.ref.shape
        self.valid = (self.ref.std() >= 8 and
                      all(np.abs(np.diff(self.ref.astype(np.float32), axis=d)).mean() >= .7
                          for d in (0, 1)))
        self.suppression = min(4, max(2, min(rh, rw)//10))

    def image(self, data):
        frame = np.frombuffer(data, dtype=np.uint8).reshape(self.height, self.width)
        return cv2.GaussianBlur(frame, (3, 3), .7)

    def match(self, data):
        if not self.valid:
            return None
        frame = self.image(data)
        response = cv2.matchTemplate(frame, self.ref, cv2.TM_CCOEFF_NORMED)
        _, score, _, (ix, iy) = cv2.minMaxLoc(response)
        if not .84 <= score <= 1.001:
            return None
        # Compare the best score with *all* other locations. Do not prefer the
        # nearest copy of a repeated row merely because it's near the previous hit.
        r = self.suppression
        response[max(0, iy-r):iy+r+1, max(0, ix-r):ix+r+1] = -1
        runner_up = cv2.minMaxLoc(response)[1]
        if runner_up >= min(.92, score-.045):
            return None
        rh, rw = self.ref.shape
        residual = cv2.absdiff(frame[iy:iy+rh, ix:ix+rw], self.ref)
        # Normalized correlation alone can match a partially covered or recolored card.
        if (residual.mean() > 15 or np.count_nonzero(residual > 48) > .085 * residual.size
                or cv2.resize(residual, (min(6, rw), min(4, rh)), interpolation=cv2.INTER_AREA).max() > 46):
            return None
        x, y, w, h = self.rect
        # Retain the user's exact subpixel margins, rather than rounding them
        # again after matching at the smaller analysis resolution.
        x += (ix - self.left) / self.width
        y += (iy - self.top) / self.height
        if (x < -.5/self.width or x+w > 1+.5/self.width or
                y < -.5/self.height or y+h > 1+.5/self.height):
            return None
        return max(0, min(1-w, x)), max(0, min(1-h, y)), score


def result(points, first, start, end, anchor, rect):
    lost_all = {"keyframes": [], "lost": [{"start": start, "end": end}]}
    ref = points[anchor]
    if not ref or abs(ref[0]-rect[0]) > 1e-8 or abs(ref[1]-rect[1]) > 1e-8:
        return lost_all
    # Independent forward/backward continuity decisions: an uncertain detection
    # may not silently seed a different target, or bridge a large jump.
    for step in (1, -1):
        last = anchor
        for i in range(anchor+step, len(points) if step > 0 else -1, step):
            current = points[i]
            if current is None:
                continue
            previous = points[last]
            distance = max(abs(current[0]-previous[0]), abs(current[1]-previous[1]))
            if distance > .25 or (abs(i-last) > 1 and current[2] < .9):
                points[i] = None
                continue
            last = i
    # Expand uncertainty one frame in each direction so rounded cut boundaries
    # and interpolation never connect two known points across a missing sample.
    unsafe = [None in points[max(0, i-1):i+2] for i in range(len(points))]
    keys, gaps = [], []
    left = None
    for i, bad in enumerate(unsafe):
        t = start if i == 0 else (first+i)/FPS
        if bad:
            if left is None:
                left = t
            continue
        if left is not None:
            gaps.append({"start": left, "end": t})
            left = None
        x, y, _ = points[i]
        # Only compress strictly stationary runs; retain both sides of a jump.
        if i >= 2 and not unsafe[i-1] and not unsafe[i-2] and points[i-2][:2] == points[i-1][:2] == (x, y):
            keys.pop()
        keys.append({"t": t, "x": x, "y": y})
    if left is not None:
        gaps.append({"start": left, "end": end})
    if not keys:
        return lost_all
    if keys[0]["t"] != start:
        keys.insert(0, {"t": start, "x": rect[0], "y": rect[1]})
    if keys[-1]["t"] < end:
        keys.append({**keys[-1], "t": end})
    return {"keyframes": keys, "lost": gaps}


def track(source, mask):
    start, end, anchor, rect = validate(mask)
    load_engine()
    streams, duration = probe(source)
    video = streams.get("video", {})
    if not mask_source_upright(video):
        raise ValueError("Normalize rotated or mirrored media before choosing a mask.")
    width, height = video.get("width", 0), video.get("height", 0)
    seconds = float(duration or 0)
    delay = max(0., float(video.get("start_time", 0) or 0))
    if (not 2 <= min(width, height) or max(width, height) > 4096 or not math.isfinite(seconds)
            or not math.isfinite(delay) or seconds <= 0 or end > seconds+2):
        raise ValueError("Choose an interval inside a Stillframe recording at most 4096 pixels per side.")
    longest = max(width, height)
    target = min(width * rect[2], height * rect[3])
    # Keep analysis bounded and fit the renderer's extra source-pixel guard.
    scale = min(1., 1280/longest, max(.25, 800/longest, 12/max(target, 1)))
    w, h = max(2, round(width*scale)), max(2, round(height*scale))
    first = math.floor(start*FPS + 1e-8)
    stop = max(first+1, math.ceil(end*FPS - 1e-8))
    seed = min(stop-1, max(first, math.floor(anchor*FPS + 1e-8)))
    matcher = None
    if seed != first:
        data, = frames(source, seed, seed+1, w, h, delay)
        matcher = Matcher(data, rect, w, h)
    points, previous, last_match = [], None, None
    for i, data in enumerate(frames(source, first, stop, w, h, delay), first):
        if matcher is None:
            matcher = Matcher(data, rect, w, h)
        if data != previous:
            last_match = matcher.match(data)
            previous = data
        points.append(last_match if delay - 1/FPS < i/FPS < seconds else None)
    return result(points, first, start, end, seed-first, rect)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--mask", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source, mask, output = args.source.resolve(), args.mask.resolve(), args.output.absolute()
    if not source.is_file() or not mask.is_file() or mask.stat().st_size > 2_000_000:
        raise ValueError("Expected a local recording and a small JSON mask.")
    if output.is_symlink() or output.resolve() in (source, mask):
        raise ValueError("Choose a separate output file.")
    motion = track(source, json.loads(mask.read_text(encoding="utf-8")))
    # No reference pixels, frame dumps or filenames in the result.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=output.parent, encoding="utf-8", delete=False) as file:
            temp = Path(file.name)
            json.dump(motion, file, separators=(",", ":"), allow_nan=False)
        os.replace(temp, output)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, OverflowError, subprocess.SubprocessError) as exc:
        sys.exit("Tracking failed: " + str(exc))
