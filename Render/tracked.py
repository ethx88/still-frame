"""Fail-closed tracking validation, interpolation and source-time composition.

The tracker and renderer use the same 60 Hz source grid. All tracked rectangles
are applied before speed changes, frame decimation, preview scaling and zoom.
No FFmpeg filter or command string is accepted from the document.
"""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import math

import art
from motion import Cut, number, path_expression, tree

HZ = 60


def numeric(v, lo, hi, label):
    if type(v) not in (int, float) or not lo <= v <= hi:
        raise ValueError(f"Invalid tracking {label}.")
    return float(v)


def _merge(windows):
    result = []
    for a, b in sorted(windows):
        if result and a <= result[-1][1]:
            result[-1] = result[-1][0], max(b, result[-1][1])
        else:
            result.append((a, b))
    return result


def _ticks(a, b, fps=HZ):
    start = math.floor(a*fps + 1e-8)
    return start, max(start+1, math.ceil(b*fps - 1e-8))


def _gate(windows, fps=HZ):
    if not windows:
        return None
    rows = [(0, "0")] if windows[0][0] else []
    for first, stop in windows:
        rows.extend([(first, "1"), (stop, "0")])
    return tree(rows, f"round(t*{fps})")


class Track:
    def __init__(self, raw, start, end, width, height):
        if not isinstance(raw, dict) or end-start > 99:
            raise ValueError("Tracking must be an object spanning at most 99 seconds.")
        frames = raw.get("keyframes")
        missing = raw.get("lost", [])
        if not isinstance(frames, list) or len(frames) > 6000:
            raise ValueError("A tracked mask needs a keyframe list (maximum 6000).")
        if not isinstance(missing, list) or len(missing) > 3000:
            raise ValueError("Tracking supports up to 3000 lost intervals per mask.")
        self.start, self.end = start, end
        self.times, self.points = [], []
        for k in frames:
            if not isinstance(k, dict):
                raise ValueError("Invalid tracking keyframe.")
            t = numeric(k.get("t"), start, end, "time")
            x = numeric(k.get("x"), 0, 1, "x")
            y = numeric(k.get("y"), 0, 1, "y")
            if (x >= 1 or y >= 1 or x+width <= x or y+height <= y or
                    x+width > 1+1e-9 or y+height > 1+1e-9):
                raise ValueError("Tracked rectangle extends outside the source.")
            if self.times and t <= self.times[-1]:
                raise ValueError("Tracking times must be strictly increasing.")
            self.times.append(t)
            self.points.append((x, y))

        lost = []
        last = start
        for gap in missing:
            if not isinstance(gap, dict):
                raise ValueError("Invalid lost interval.")
            a = numeric(gap.get("start"), last, end, "lost interval start")
            b = numeric(gap.get("end"), a, end, "lost interval end")
            if b <= a:
                raise ValueError("Lost intervals must have positive length.")
            lost.append((a, b))
            last = b
        lost = _merge(lost)
        if not frames and lost != [(start, end)]:
            raise ValueError("Tracking without samples must mark the entire span as lost.")

        # A sample in a lost range may be only a placeholder. Divide the track
        # into independent safe runs, never interpolating across such a range.
        self.runs, self.anchors = [], []
        missing_samples = []
        a = start
        for b, after in lost + [(end, end)]:
            if b > a:
                first = bisect_left(self.times, a)
                stop = bisect_left(self.times, b) if b < end else len(frames)
                if first == stop:
                    missing_samples.append((a, b))
                else:
                    self.runs.append((b, first, stop))
                    self.anchors.append(a)
            a = after
        self.lost = _merge(lost + missing_samples)

    def point(self, t):
        j = bisect_right(self.anchors, t) - 1
        if j < 0 or t >= self.runs[j][0]:
            return None
        _, first, stop = self.runs[j]
        k = bisect_right(self.times, t, first, stop)
        if k == first:
            return self.points[first]
        if k == stop:
            return self.points[stop-1]
        f = (t-self.times[k-1]) / (self.times[k]-self.times[k-1])
        x, y = self.points[k-1]
        x1, y1 = self.points[k]
        return x+(x1-x)*f, y+(y1-y)*f


@dataclass
class Placement:
    x: str
    y: str
    w: int
    h: int
    enable: str


def _placement(m, width, height, graph):
    tr = m.tracking
    guard = {"solid": 4, "blur": 2, "highlight": 0}[m.kind]
    def extent(fraction, edge):
        # Even geometry for 4:2:0. Include a chroma cell for the outward
        # rounding of a moving top-left which may land between whole pixels.
        return min(edge, 2 * math.ceil(fraction * edge / 2) + 2 * guard + 2)
    w, h = extent(m.width, width), extent(m.height, height)
    lo, hi = _ticks(m.start, m.end)
    unavailable = set()
    for start, end in tr.lost:
        first, stop = _ticks(start, end)
        unavailable.update(range(first, stop))
    if m.kind == "highlight" and tr.lost:
        # Output fps may select a neighboring source tick. Let the outline
        # disappear conservatively near loss boundaries rather than display
        # an untrusted position for part of a frame at fast playback rates.
        i = 0
        for cut in graph.cuts:
            while i < len(tr.lost) and tr.lost[i][1] <= cut.start:
                i += 1
            j = i
            guard_ticks = max(1, math.ceil(HZ * cut.rate / graph.fps))
            while j < len(tr.lost) and tr.lost[j][0] < cut.end:
                first, stop = _ticks(*tr.lost[j])
                unavailable.update(range(max(lo, first-guard_ticks), first))
                unavailable.update(range(stop, min(hi, stop+guard_ticks)))
                j += 1
    x, y, windows = [], [], []
    for tick in range(lo, hi):
        point = None if tick in unavailable else tr.point(max(m.start, tick / HZ))
        if point is None:
            x.append(0)
            y.append(0)
            continue
        px, py = point
        x.append(min((width-w)//2, max(0, math.floor(px*width/2)-guard//2)))
        y.append(min((height-h)//2, max(0, math.floor(py*height/2)-guard//2)))
        if windows and windows[-1][1] == tick:
            windows[-1] = windows[-1][0], tick+1
        else:
            windows.append((tick, tick+1))
    if not windows:
        return None
    def axis(values, maximum):
        # Fit in chroma cells with <0.5-cell error, then round back to recover
        # exact pixels. The generated balanced tree is bounded by 5941 samples.
        expression = path_expression(values, var="round(t*60)", offset=lo, tol=.2)
        return f"clip(2*round({expression}),0,{maximum})"
    return Placement(axis(x, width-w), axis(y, height-h), w, h, _gate(windows))


def _moving_paint(graph, src, m, p, name, width, height):
    ink = f"ink{name}"
    graph.add(f"color=c=0x{m.color[1:]}:s={p.w}x{p.h}:r=60,trim=end_frame=1[{ink}]")
    if m.kind == "highlight":
        matte = name + ".pgm"
        stroke = min(width, height) * (.003 + .012*m.strength)
        art.outline(graph.tmp/matte, p.w, p.h, 0, stroke)
        graph.add(f"[{ink}]{graph.graphic(matte)}alphamerge[outline{name}]")
        ink = f"outline{name}"
    graph.add(f"[{src}][{ink}]overlay=x='{p.x}':y='{p.y}':enable='{p.enable}'[{name}]")
    return name


def _lost(masks):
    return _merge((a, b) for m in masks if m.tracking and m.kind != "highlight"
                  for a, b in m.tracking.lost)


def _blackout(graph, src, windows, fps, label):
    gate = _gate(_merge(windows), fps)
    if not gate:
        return src
    graph.add(f"[{src}]drawbox=x=0:y=0:w=iw:h=ih:color=0x000000:t=fill:enable='{gate}'[{label}]")
    return label


def output_guard(graph, src, width, height):
    """Conservatively cover lost intervals again on the encoded clock.

    Timing conversion can select the first frame after a loss just before its
    nominal time. Intersect each loss with the kept segments, not wall time.
    The source-clock pass still covers any repeated or decimated samples.
    """
    gaps = _lost(graph.masks)
    windows = []
    i = 0
    for c in graph.cuts:
        while i < len(gaps) and gaps[i][1] <= c.start:
            i += 1
        j = i
        while j < len(gaps) and gaps[j][0] < c.end:
            a, b = max(c.start, gaps[j][0]), min(c.end, gaps[j][1])
            if b > a:
                windows.append(_ticks(c.position(a), c.position(b), graph.fps))
            j += 1
    covers = [m.box(width, height, active) for m in graph.masks
              if m.kind == "solid" and not m.tracking and (active := m.active(graph.cuts, graph.fps))]
    if covers:
        graph.add(f"[{src}]" + ",".join(covers) + "[staticCovers]")
        src = "staticCovers"
    return _blackout(graph, src, windows, graph.fps, "protectedOutput")


def compose(graph, src, style, width, height):
    if width % 2 or height % 2:
        raise ValueError("Tracked masks require an even-sized source.")
    clock = [Cut(0, graph.cuts[-1].end, 1, 0)]
    solids, blurs, highlights = [], [], []
    for i, m in enumerate(graph.masks):
        if m.tracking:
            p = _placement(m, width, height, graph)
            if p is None:
                continue
        else:
            active = m.active(clock, HZ)
            if not active:
                continue
            x, y, w, h = m.rect(width, height)
            p = Placement(str(x), str(y), w, h, active)
        {"solid": solids, "blur": blurs, "highlight": highlights}[m.kind].append((i, m, p))

    def paint(layer, items, pass_name):
        for i, m, p in items:
            label = f"mask{pass_name}{i}"
            if m.tracking:
                layer = _moving_paint(graph, layer, m, p, label, width, height)
            else:
                graph.add(f"[{layer}]{m.box(width, height, p.enable)}[{label}]")
                layer = label
        return layer

    if style.get("effect") in ("mono", "warm"):
        operation = ("lutyuv=u=128:v=128" if style["effect"] == "mono"
                     else "lutyuv=u='clip(val-11,16,240)':v='clip(val+7,16,240)'")
        graph.add(f"[{src}]{operation}[grade60]")
        src = "grade60"
    if blurs:
        src = paint(src, solids, "before")
    for i, m, p in blurs:
        sigma = number(min(65, max(1.0, min(width, height)*.048*m.strength)))
        graph.add(f"[{src}]split=2[main60{i}][local60{i}]")
        graph.add(f"[local60{i}]crop={p.w}:{p.h}:'{p.x}':'{p.y}',"
                  f"gblur=sigma={sigma}:steps=2:enable='{p.enable}'[patch60{i}]")
        graph.add(f"[main60{i}][patch60{i}]overlay=x='{p.x}':y='{p.y}':"
                  f"enable='{p.enable}'[blur60{i}]")
        src = f"blur60{i}"
    src = paint(src, highlights, "highlight")
    src = paint(src, solids, "solid")
    return _blackout(graph, src, [_ticks(a, b) for a, b in _lost(graph.masks)], HZ, "protectedSource")
