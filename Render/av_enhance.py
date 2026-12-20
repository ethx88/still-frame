"""Camera compositing and optional audio cleanup for Stillframe's offline FFmpeg render."""
import math
import re
from collections import defaultdict

from motion import number, tree


def enabled(style, name):
    value = style.get(name, False)
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be true or false.")
    return value


def mic_cleanup(samples):
    # At 48 kHz afftdn adds two 600-sample analysis hops. Pad and compensate
    # once *after* concatenation; multiple edits must not accumulate delay.
    return ("apad=pad_len=2400,highpass=f=75:p=2,afftdn=nr=12:nf=-45:tn=1:gs=6,"
            f"atrim=start_sample=1200:end_sample={samples+1200},asetpts=N/SR/TB,")


def master_filter(style, duration):
    # One-pass R128 for the combined mix. Below one 400ms gating block the
    # loudness estimate can be undefined, so use just the limiter for tiny edits.
    normalize = enabled(style, "normalizeAudio") and duration >= .4
    level = "loudnorm=I=-16:LRA=11:TP=-1.5,aresample=48000," if normalize else ""
    return level + "alimiter=limit=0.97:level=false:latency=1"


def _border_image(path, side, border, radius, color):
    """Write a static inside stroke. The outer mask is applied after compositing.

    Build runs rather than allocating per-pixel Python objects for a 4K circle.
    """
    inner = max(0, radius - border)
    rgba = bytes.fromhex(color[1:])
    solid, clear = rgba + b"\xff", bytes(4)
    opaque = solid * side
    with path.open("wb") as out:
        out.write(f"P7\nWIDTH {side}\nHEIGHT {side}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n".encode())
        for y in range(side):
            depth = min(y, side - 1 - y) - border
            if depth < 0:
                out.write(opaque)
                continue
            dy = max(0, inner - depth - .5)
            x = border + inner - math.sqrt(max(0, inner * inner - dy * dy))
            pixels = min(side // 2 - 1, int(x))
            edge = rgba + bytes([round(255 * min(1, x - pixels))])
            line = solid * pixels
            out.write(line + edge + clear * (side - 2*pixels - 2) + edge + line)


def _positions(anchor, margin, w, h, side):
    left, right = margin, w - side - margin
    top, bottom = margin, h - side - margin
    corners = {"top-left": (left, top), "top-right": (right, top),
               "bottom-left": (left, bottom), "bottom-right": (right, bottom)}
    if anchor not in corners:
        raise ValueError("Invalid camera position.")
    home = corners[anchor]
    return sorted(set(corners.values()), key=lambda p: (math.dist(home, p), p))


_TRAVEL = .26


def _pre_roll_excursion(path, hits, fps, side, clearance):
    # One isolated home -> away -> home leg only. Advance the outbound
    # move by whole output ticks so the same eased samples and peak step
    # replay earlier; leave the return, corners and original routing alone.
    if not hits or len(path) != 3 or path[0][1] != path[2][1]:
        return path
    when, away = path[1]
    home = path[0][1]
    arrival = when + _TRAVEL
    if arrival > path[2][0] or (home[0] != away[0] and home[1] != away[1]):
        return path

    def at(t, start):
        u = max(0, min(1, (t - start) / _TRAVEL))
        eased = u*u*(3-2*u)
        return tuple(a+(b-a)*eased for a,b in zip(home, away))

    def crosses(hit, start, until):
        lo, hi = max(hit[0], start), min(hit[1], until)
        if lo > hi:
            return False
        # Axis-aligned, monotone easing: the two endpoint rectangles bound
        # every intermediate position during this click's visible interval.
        a, b = at(lo, start), at(hi, start)
        return all(min(a[i],b[i])-clearance <= hit[2+i] <= max(a[i],b[i])+side+clearance
                   for i in range(2))

    first = min((h[0] for h in hits if crosses(h, when, arrival)), default=None)
    if first is None:
        return path
    shift = (math.ceil((arrival-first)*fps) + 1) / fps
    earlier = when - shift
    if not 0 < shift <= _TRAVEL or earlier < 0:
        return path
    if any(crosses(h, earlier, arrival) for h in hits):
        return path
    return [path[0], (earlier, away), path[2]]


def _placement(corners, records, cuts, motion, w, h, sw, sh, side, *, pre_roll=False):
    """Plan moves in output time, keeping the user's preferred corner when free."""
    home = corners[0]
    if not records or len(corners) == 1:
        return home
    # An interval sweep handles overlapping clicks without repeatedly crossing
    # the frame. Ignore clicks cut out of the project or cropped away by zoom.
    changes = defaultdict(list)
    cut_index = 0
    clearance = max(4, min(w, h) * .035)
    # Only consider simple constant-scale 1x highlight moves. Keep storage
    # and the extra geometric check bounded; complex projects route as before.
    hits = [] if pre_roll and len(cuts) == 1 and cuts[0].rate == 1 and len(motion.starts) == 1 else None
    for when, x, y, kind in records:
        if kind not in ("click", "down", "mousedown"):
            continue
        while cut_index < len(cuts) and when >= cuts[cut_index].end:
            cut_index += 1
        if cut_index == len(cuts):
            break
        cut = cuts[cut_index]
        if when < cut.start:
            continue
        t = cut.position(when)
        px, py = motion.project((x, y), t, sw, sh)
        if px < 0 or py < 0 or px > sw or py > sh:
            continue
        px += (w-sw)//2
        py += (h-sh)//2
        if hits is not None:
            if len(hits) == 64:
                hits = None
            else:
                # At 1x the rendered click ring lasts at most .38 output
                # seconds and never crosses the retained end.
                hits.append((t, min(t+.38, cut.stop), px, py))
        for at in corners:
            u, v = at
            if u-clearance <= px <= u+side+clearance and v-clearance <= py <= v+side+clearance:
                changes[max(0, t - .34)].append((at, 1))
                changes[t + 1.05].append((at, -1))
    counts = {corner: 0 for corner in corners}
    path = [(0, home)]
    for when, updates in sorted(changes.items()):
        if when >= cuts[-1].stop:
            break
        for at, delta in updates:
            counts[at] += delta
        current = path[-1][1]
        # Stay put if no better corner exists. Ties favor the closest free corner.
        candidate = home if counts[home] == 0 else min(
            corners, key=lambda p: (counts[p], p != current, math.dist(p, current)))
        if candidate == current:
            continue
        if when == 0:
            path[0] = (0, candidate)
        else:
            path.append((when, candidate))
    if len(path) == 1:
        return path[0][1]
    path = _pre_roll_excursion(path, hits, motion.fps, side, clearance)

    def axis(index):
        rows = [(0, str(path[0][1][index]))]
        for i in range(1, len(path)):
            when, point = path[i]
            old, new = path[i-1][1][index], point[index]
            if old == new:
                continue
            nxt = path[i+1][0] if i+1 < len(path) else cuts[-1].stop
            duration = min(_TRAVEL, nxt - when)
            if duration >= 1/motion.fps:
                u = f"clip((t-{number(when)})/{number(duration)},0,1)"
                expr = f"{old}+({new-old})*({u})*({u})*(3-2*({u}))"
                rows.append((when, expr))
                rows.append((when + duration, str(new)))
            else:
                rows.append((when, str(new)))
        return tree(rows, "t")
    return axis(0), axis(1)


def composite_camera(graph, base, style, records, motion, w, h, sw, sh, side, first_frame=0):
    """Consume the square-cropped camSquare label and return the overlay label."""
    shape = style.get("cameraShape", "circle")
    if shape not in ("circle", "rounded", "square"):
        raise ValueError("Choose a circle, rounded or square camera.")
    radius = {"circle": side / 2, "rounded": side * .21, "square": 0}[shape]
    width = style.get("cameraBorderWidth", 0)
    if type(width) not in (int, float) or not 0 <= width <= 32:
        raise ValueError("cameraBorderWidth must be between 0 and 32 px.")
    width = min(round(width), max(0, (side - 2) // 2))
    color = style.get("cameraBorderColor", "#FFFFFF")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError("cameraBorderColor must be #RRGGBB.")
    face = "camSquare"
    if width:
        _border_image(graph.tmp / "camLine.pam", side, width, radius, color)
        graph.overlay(face, graph.graphic("camLine.pam"), "camLined", 0, 0)
        face = "camLined"
    if radius:
        graph.mask(face, "camBadge", side, side, radius)
        face = "camBadge"
    edge = min(w, h)
    margin = min((edge-side)//2, round(edge * .036))
    corners = _positions(style.get("cameraPosition", "bottom-right"), margin, w, h, side)
    points = records if enabled(style, "cameraAvoidClicks") else []
    x, y = _placement(corners, points, graph.cuts, motion, w, h, sw, sh, side,
                      pre_roll=not graph.masks and first_frame == 0 and style.get("showClicks", True))
    graph.overlay(base, f"[{face}]", "webcam", x, y, first_frame=first_frame)
    return "webcam"
