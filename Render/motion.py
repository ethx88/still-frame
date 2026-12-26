"""Source-clock edits and compact FFmpeg motion curves for Stillframe."""
import bisect
import math
from dataclasses import dataclass
from fractions import Fraction


def number(x):
    return f"{x:.9f}".rstrip("0").rstrip(".") or "0"


def bounded(x, low, high):
    return min(high, max(low, x))


def tree(rows, var):
    """(start, expression) -> balanced if tree, not a deep nested linear scan."""
    def branch(start, end):
        if start + 1 == end:
            return rows[start][1]
        mid = (start + end) // 2
        return f"if(lt({var},{number(rows[mid][0])}),{branch(start, mid)},{branch(mid, end)})"
    return branch(0, len(rows))


@dataclass
class Cut:
    start: float
    end: float
    rate: float
    offset: float

    def position(self, t):
        return self.offset + (t - self.start) / self.rate

    @property
    def stop(self):
        return self.position(self.end)


def source_runs(cuts):
    """Collapse only truly touching intervals at the same source rate."""
    runs = []
    for cut in cuts:
        if runs and runs[-1][1] == cut.start and runs[-1][2] == cut.rate:
            start, _, rate, offset, _ = runs[-1]
            # Keep the end of the original accumulated project clock;
            # recomputing a merged floating-point duration can round differently.
            runs[-1] = (start, cut.end, rate, offset, cut.stop)
        else:
            runs.append((cut.start, cut.end, cut.rate, cut.offset, cut.stop))
    return runs


@dataclass
class Zoom:
    start: float
    end: float
    x: float
    y: float
    scale: float

    @property
    def ramp(self):
        return min(.35, (self.end - self.start) / 2)

    def at(self, t):
        u = bounded(min(t - self.start, self.end - t) / self.ramp, 0, 1)
        return 1 + (self.scale - 1) * u * u * (3 - 2 * u)


class Motion:
    """Mirror the editor's smoothstep curve and left/right clipping decisions."""
    def __init__(self, cuts, zooms, fps):
        # Resolve overlaps in original list order, then intersect with each cut.
        # Each window records its original zoom to preserve easing over a cut.
        import heapq
        windows, queue = [], []
        changes = sorted([(z.start, i) for i, z in enumerate(zooms)] +
                         [(z.end, -1) for z in zooms])
        for (t, i), (end, _) in zip(changes, changes[1:]):
            if i >= 0:
                heapq.heappush(queue, i)
            while queue and zooms[queue[0]].end <= t:
                heapq.heappop(queue)
            if queue and end > t:
                windows.append((t, end, zooms[queue[0]]))
        self.fps = fps
        self.starts = [0]
        self.values = [None]
        ends = [w[1] for w in windows]
        for cut in cuts:
            i = bisect.bisect_right(ends, cut.start)
            while i < len(windows):
                start, end, z = windows[i]
                if start >= cut.end:
                    break
                a = cut.position(max(start, cut.start))
                b = cut.position(min(end, cut.end))
                self.starts.extend([a, b])
                self.values.extend([(cut, z), None])
                i += 1
        # Use zoompan's existing output-frame admission for frame-sampled
        # overlays too. A floating-point edit offset can be just after the
        # exact tick already selected by zoompan.
        self.frame_starts = [math.ceil(pos * fps - 1e-7) for pos in self.starts]

    def filter(self, width, height):
        if len(self.starts) == 1:
            return f"scale={width}:{height}:flags=lanczos"
        zrows, xrows, yrows = [], [], []
        for first_frame, active in zip(self.frame_starts, self.values):
            if not active:
                zexp, cx, cy = "1", ".5", ".5"
            else:
                c, z = active
                a, b = number(c.position(z.start)), number(c.position(z.end))
                t = f"on/{self.fps}"
                ramp = number(z.ramp / c.rate)
                u = f"clip(min({t}-({a}),{b}-{t})/{ramp},0,1)"
                zexp = f"st(0,{u});1+{number(z.scale-1)}*ld(0)*ld(0)*(3-2*ld(0))"
                cx, cy = number(z.x), number(z.y)
            for rows, val in ((zrows, zexp), (xrows, cx), (yrows, cy)):
                if rows and rows[-1][0] == first_frame:
                    rows.pop()
                if not rows or rows[-1][1] != val:
                    rows.append((first_frame, val))
        return ("format=yuv444p,"
                f"zoompan=z='{tree(zrows,'on')}'"
                f":x='iw*({tree(xrows,'on')}-0.5/zoom)'"
                f":y='ih*({tree(yrows,'on')}-0.5/zoom)'"
                f":d=1:s={width}x{height}:fps={self.fps}")

    def project(self, point, t, width, height, *, frame=None):
        # Camera avoidance still projects continuous click time. Only the
        # cursor/halo sampled at an actual output frame use the zoompan gate.
        index = (bisect.bisect_right(self.starts, t) if frame is None else
                 bisect.bisect_right(self.frame_starts, frame))
        active = self.values[index - 1]
        x, y = point
        if active:
            cut, zoom = active
            scale = zoom.at(cut.start + (t - cut.offset) * cut.rate)
            left = bounded(zoom.x - .5 / scale, 0, 1 - 1 / scale)
            top = bounded(zoom.y - .5 / scale, 0, 1 - 1 / scale)
            x, y = (x - left) * scale, (y - top) * scale
        return (x * width, y * height)


def path_expression(values, var="n", offset=1, tol=.65):
    """Online, bounded-error straight-line fitting in screen pixels.

    For fixed start point, intersect permissible slope intervals. Close the line
    when the interval empties. This shrinks long constant/linear mouse traces.
    FFmpeg's overlay counter starts at one, crop's at zero.
    """
    rows = []
    i, length = 0, len(values)
    while i < length:
        lo, hi = -math.inf, math.inf
        j = i + 1
        while j < length:
            delta = values[j] - values[i]
            new_lo = max(lo, (delta - tol) / (j - i))
            new_hi = min(hi, (delta + tol) / (j - i))
            if new_lo > new_hi:
                break
            lo, hi = new_lo, new_hi
            j += 1
        slope = bounded(0, lo, hi)
        expr = number(values[i])
        if slope:
            expr += f"+({number(slope)})*({var}-{i+offset})"
        rows.append((i + offset, expr))
        i = j
    return tree(rows, var)


def _cut_end_frames(cuts, fps):
    """Yield the first output frame in or after each following cut."""
    def span(c):
        return fps * (Fraction(str(c.end)) - Fraction(str(c.start))) / Fraction(str(c.rate))

    # Accumulate an outward-rounded interval in fixed-point *frames*. This
    # is not a tolerance: if the endpoints give different ceilings, resolve
    # the exact decimal/rational prefix. Usually no growing denominator is
    # needed, even with many distinct rates in a saved project.
    unit = 1 << 64
    low = high = exact_count = 0
    exact = Fraction()
    for i in range(len(cuts) - 1):
        length = span(cuts[i])
        tick, remainder = divmod(length.numerator * unit, length.denominator)
        low += tick
        high += tick + bool(remainder)
        first = -(-low // unit)
        if first != -(-high // unit):
            for j in range(exact_count, i):
                exact += span(cuts[j])
            exact += length
            exact_count = i + 1
            first = math.ceil(exact)
            low, remainder = divmod(exact.numerator * unit, exact.denominator)
            high = low + bool(remainder)
        yield first


def _pointer_windows(cuts):
    """Only exact touching equal-rate pieces share pointer sample bounds."""
    bounds = []
    first = 0
    for end in range(1, len(cuts) + 1):
        if (end < len(cuts) and cuts[end - 1].end == cuts[end].start and
                cuts[end - 1].rate == cuts[end].rate):
            continue
        bounds.extend([(cuts[first].start, cuts[end - 1].end)] * (end - first))
        first = end
    return bounds


def cursor_tracks(events, cuts, motion, frames, width, height, smooth, *,
                  continuous_splits=False):
    """Project cursor and each click without crossing a removed gap, rate or hide."""
    # Keep the exact original cut-frame ownership and source-time mapping.
    # Only interpolation, smoothing and click lifetime use a continuous
    # source window when a split removes no source and changes no rate.
    windows = _pointer_windows(cuts) if continuous_splits and len(cuts) > 1 else None
    times = [e[0] for e in events]
    clicks = [e for e in events if e[3] in ("click", "down", "mousedown")]
    clicks_at = [e[0] for e in clicks]
    cut_index = 0
    cut_frames = _cut_end_frames(cuts, motion.fps)
    next_cut_frame = next(cut_frames, frames)
    pointer, halo, phase = [], [], []
    hidden = (-10000., -10000.)
    interpolation_gap = .15
    for frame in range(frames):
        t = frame / motion.fps
        while frame >= next_cut_frame:
            cut_index += 1
            next_cut_frame = next(cut_frames, frames)
        cut = cuts[cut_index]
        begin, end = windows[cut_index] if windows is not None else (cut.start, cut.end)
        # The first included frame can precede the floating-point offset
        # by a rounding error. Don't read before the selected cut's start.
        source = cut.start + ((t - cut.offset) * cut.rate if t >= cut.offset else 0.)
        i = bisect.bisect_right(times, source + 1e-8) - 1
        pos = hidden
        if i >= 0 and events[i][3] != "hide":
            a, x, y, _ = events[i]
            sparse_next = False
            if i + 1 < len(events):
                b, x1, y1, kind = events[i + 1]
                gap = b - a
                sparse_next = kind != "hide" and gap > interpolation_gap
                if kind != "hide" and .00001 < gap <= interpolation_gap and b < end:
                    u = bounded((source - a) / gap, 0, 1)
                    x += u * (x1 - x)
                    y += u * (y1 - y)
            # Short, symmetric, time-domain filter. Do not shift interaction
            # points, smear hidden coordinates, or leak samples from a cut.
            if smooth:
                radius = .09 * smooth
                left = bisect.bisect_left(times, max(source - radius, begin))
                right = bisect.bisect_left(times, min(source + radius, end))
                if sparse_next:
                    # Keep a sparse hold from anticipating the next position.
                    right = min(right, i + 1)
                if right > left and right - left <= 128:
                    sx, sy, total, mix = 0., 0., 0., smooth
                    for at, ex, ey, kind in events[left:right]:
                        if kind == "hide":
                            mix = 0.
                            break
                        if kind in ("click", "down", "mousedown"):
                            mix = min(mix, abs(at - source) / radius)
                        weight = max(0, 1 - abs(at - source) / radius)
                        sx += ex * weight
                        sy += ey * weight
                        total += weight
                    if total:
                        x += (sx / total - x) * mix
                        y += (sy / total - y) * mix
            pos = motion.project((x, y), t, width, height, frame=frame)
        pointer.append(pos)
        i = bisect.bisect_right(clicks_at, source + 1e-8) - 1
        if i >= 0 and clicks_at[i] >= begin and source - clicks_at[i] < .38:
            halo.append(motion.project(clicks[i][1:3], t, width, height, frame=frame))
            phase.append(bounded(int(11 * (source - clicks_at[i]) / .38), 0, 10))
        else:
            halo.append(hidden)
            phase.append(0)
    return pointer, halo, phase


def click_tracks(events, cuts, motion, frames, width, height, *, continuous_splits=False):
    """Project only click highlights when the cursor is not displayed.

    Match cursor_tracks' retained-window admission, output/source clock,
    halo lifetime and age. Do not build the unused cursor index, interpolation
    or smoothing track. The original cursor path remains unchanged.
    """
    windows = _pointer_windows(cuts) if continuous_splits and len(cuts) > 1 else None
    clicks = [e for e in events if e[3] in ("click", "down", "mousedown")]
    clicks_at = [e[0] for e in clicks]
    cut_index = 0
    cut_frames = _cut_end_frames(cuts, motion.fps)
    next_cut_frame = next(cut_frames, frames)
    halo, phase = [], []
    hidden = (-10000., -10000.)
    for frame in range(frames):
        t = frame / motion.fps
        while frame >= next_cut_frame:
            cut_index += 1
            next_cut_frame = next(cut_frames, frames)
        cut = cuts[cut_index]
        begin = windows[cut_index][0] if windows is not None else cut.start
        source = cut.start + ((t - cut.offset) * cut.rate if t >= cut.offset else 0.)
        i = bisect.bisect_right(clicks_at, source + 1e-8) - 1
        if i >= 0 and clicks_at[i] >= begin and source - clicks_at[i] < .38:
            halo.append(motion.project(clicks[i][1:3], t, width, height, frame=frame))
            phase.append(bounded(int(11 * (source - clicks_at[i]) / .38), 0, 10))
        else:
            halo.append(hidden)
            phase.append(0)
    return halo, phase
