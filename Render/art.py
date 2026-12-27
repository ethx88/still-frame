"""Generate tiny raster assets locally; no Pillow or bundled fonts required."""
from bisect import bisect_right
from fractions import Fraction
from math import ceil, hypot, sqrt
from motion import bounded


def mask(path, width, height, radius):
    # Anti-aliased, one-byte luma mask. Only the edge pixels need calculation.
    r = min(radius, width / 2, height / 2)
    with path.open("wb") as f:
        f.write(f"P5\n{width} {height}\n255\n".encode())
        full = bytes([255]) * width
        for y in range(height):
            dy = r - min(y + .5, height - .5 - y)
            if dy <= 0:
                f.write(full)
            else:
                edge = r - sqrt(max(0, r*r - dy*dy))
                i = int(edge)
                alpha = round(255 * (1 - (edge - i)))
                ramp = bytes(i) + bytes([alpha])
                f.write(ramp + full[2*len(ramp):] + ramp[::-1])


def outline(path, width, height, radius, stroke):
    # A monochrome matte over a flat color keeps large borders inexpensive.
    thickness = min(max(1, round(stroke)), min(width, height) // 2)
    r = min(radius, width / 2, height / 2)
    inner = max(0, r - thickness)
    with path.open("wb") as f:
        f.write(f"P5\n{width} {height}\n255\n".encode())
        full = bytes([255]) * width
        for y in range(height):
            margin = min(y + .5, height - .5 - y)
            if margin <= thickness:
                f.write(full)
                continue
            dy = max(0, inner + thickness - margin)
            edge = thickness + inner - sqrt(max(0, inner*inner - dy*dy))
            i = int(edge)
            rim = full[:i] + bytes([round((edge-i)*255)])
            if 2*len(rim) > width:
                f.write(full)
            else:
                f.write(rim + bytes(width-2*len(rim)) + rim[::-1])


def _rgb_gradient(w, h, width, height, sw, sh, r, blur, color, other, shadow):
    # Only fixed coordinate fractions and integer channel deltas are
    # shared. Keep the original sum/multiply/round order and shadow math.
    red, green, blue = color
    dr, dg, db = (other[i] - color[i] for i in range(3))
    weights_x = [x / (w-1) for x in range(w)]
    xs = [abs(((x+.5)/w-.5)*width) - sw/2 + r for x in range(w)] if shadow else []
    pixels = bytearray()
    for y in range(h):
        weight_y = y / (h-1)
        dy = abs(((y+.5)/h-.5)*height - blur*.44) - sh/2 + r
        for x, weight_x in enumerate(weights_x):
            if shadow:
                dx = xs[x]
                edge = (hypot(dx, dy) if dx > 0 and dy > 0 else max(dx, dy)) - r
                factor = 1 - .36 * bounded(1 - edge / (blur * 2), 0, 1)**2
            else:
                factor = 1
            weight = .5 * (weight_x + weight_y)
            pixels.extend((round((red+dr*weight) * factor),
                           round((green+dg*weight) * factor),
                           round((blue+db*weight) * factor)))
    return pixels


def _solid_shadow_span(w, h, height, sh, r, blur, color, shaded, xs, start, stop):
    # The admitted central dx<=0 span is constant on each row. If dy<=0,
    # max(dx,dy)-r<=0, so the original factor is fully shaded; otherwise
    # max(dx,dy) is exactly dy. Only those columns can share RGB bytes.
    left, right = xs[:start], xs[stop:]
    span = stop - start
    def pixel(dx, dy):
        edge = (hypot(dx, dy) if dx > 0 and dy > 0 else max(dx, dy)) - r
        factor = 1 - .36 * bounded(1 - edge / (blur * 2), 0, 1)**2
        if factor == 1:
            return color
        if factor == 1 - .36:
            return shaded
        return bytes(round(c * factor) for c in color)
    pixels = bytearray()
    for y in range(h):
        dy = abs(((y+.5)/h-.5)*height - blur*.44) - sh/2 + r
        for dx in left:
            pixels.extend(pixel(dx, dy))
        pixels.extend((shaded if dy <= 0 else pixel(0., dy)) * span)
        for dx in right:
            pixels.extend(pixel(dx, dy))
    return pixels


def backdrop(path, bg, width, height, sw, sh, radius, gradient=None, shadow=True):
    """A small constant image with a soft shadow under the screen."""
    color = bytes.fromhex(bg[1:])
    other = bytes.fromhex(gradient[1:]) if gradient else None
    scale = min(1, 384 / max(width, height))
    w, h = max(2, round(width * scale)), max(2, round(height * scale))
    blur = min(width, height) * .033
    r = min(radius, sw/2, sh/2)
    pixels = bytearray()
    with path.open("wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode())
        if not shadow and other is None:
            f.write(color * (w * h))
            return
        if other and len(color) == len(other) == 3 and width > 0 and height > 0:
            f.write(_rgb_gradient(w, h, width, height, sw, sh, r, blur,
                                  color, other, shadow))
            return
        xs = [abs(((x+.5)/w-.5)*width) - sw/2 + r for x in range(w)] if shadow else []
        shaded = bytes(round(c * (1 - .36)) for c in color)
        # Bound the admitted geometry to ordinary validated canvas inputs,
        # leaving legacy/outlier direct-helper behavior on its old path.
        if (gradient is None and shadow is True and len(color) == 3 and
            all(type(v) in (int, float) for v in (width, height, sw, sh, radius)) and
            0 < sw <= width <= 4096 and 0 < sh <= height <= 4096 and
            0 <= radius <= 4096 and blur > 0):
            inside = [i for i, dx in enumerate(xs) if dx <= 0]
            if len(inside) >= max(8, (w+1)//2):
                start, stop = inside[0], inside[-1]+1
                if len(inside) == stop-start:
                    f.write(_solid_shadow_span(w, h, height, sh, r, blur,
                                               color, shaded, xs, start, stop))
                    return
        for y in range(h):
            dy = abs(((y+.5)/h-.5)*height - blur*.44) - sh/2 + r
            for x in range(w):
                if shadow:
                    dx = xs[x]
                    # Distance to a rounded rectangle needs a hypotenuse
                    # only when outside both sides, in the corner quadrant.
                    edge = (hypot(dx, dy) if dx > 0 and dy > 0 else max(dx, dy)) - r
                    factor = 1 - .36 * bounded(1 - edge / (blur * 2), 0, 1)**2
                else:
                    factor = 1
                if other:
                    weight = .5 * (x / (w-1) + y / (h-1))
                    pixels.extend(round((c+(b-c)*weight) * factor) for c,b in zip(color, other))
                elif factor == 1:
                    pixels.extend(color)
                elif factor == 1 - .36:
                    pixels.extend(shaded)
                else:
                    pixels.extend(round(c * factor) for c in color)
        f.write(pixels)


def pam(path, width, height, data):
    header = f"P7\nWIDTH {width}\nHEIGHT {height}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n"
    path.write_bytes(header.encode("ascii") + data)


def arrow(path, side):
    poly = [(3, 2), (4, 26), (10, 20), (15, 30), (20, 27.5), (15, 18), (24, 18)]
    edges = []
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = x2-x1, y2-y1
        edges.append((x1, y1, y2, dx, dy, dx*dx + dy*dy))
    data = bytearray()
    scale = side / 32
    xs = [(i+.5) / scale for i in range(side)]
    for j in range(side):
        y = (j+.5) / scale
        # A row's crossing abscissae and projection terms are shared by
        # every pixel. Preserve the original strict crossing comparison,
        # half-pixel coordinates and arithmetic order, not a new raster.
        crossings, row = [], []
        for x1, y1, y2, dx, dy, denom in edges:
            ry = y-y1
            if (y1 > y) != (y2 > y):
                crossings.append(x1 + ry*dx/dy)
            row.append((x1, ry, ry*dy, dx, dy, denom))
        crossings.sort()
        for x in xs:
            inside = (len(crossings) - bisect_right(crossings, x)) & 1
            d = 40.
            for x1, ry, ydot, dx, dy, denom in row:
                rx = x-x1
                p = (rx*dx + ydot) / denom
                # The polygon has finite nonzero edges. Clamp the same
                # endpoints as bounded(), including exact zero and one.
                p = 0 if p <= 0 else 1 if p >= 1 else p
                distance = hypot(rx-dx*p, ry-dy*p)
                if distance < d:
                    d = distance
            d = d if inside else -d
            fill = bounded(.5+(d-.55)*scale, 0, 1)
            alpha = bounded(.5+(d+1.35)*scale, 0, 1)
            gray = round(255 - fill * 239)
            data.extend((gray, gray, gray, round(255 * alpha)))
    pam(path, side, side, data)

def rings(path, side, color='#3CC8FF'):
    rgb = bytes.fromhex(color[1:])
    if side <= 0:
        pam(path, side*11, side, b"")
        return
    # Each age tile uses the same radial field. Pixel centers are exactly
    # symmetric around side/2 (including the odd-size center). Compute one
    # quadrant and mirror RGBA pixels/rows, not bytes or age tiles. Keep
    # the original hypot, radius, alpha arithmetic and PAM layout.
    half, mirror = (side+1)//2, side//2
    stride = side * 11 * (len(rgb)+1)
    data = bytearray(stride * side)
    palette = tuple(rgb + bytes([a]) for a in range(256))
    thickness = max(1, side*.026)
    phases = []
    for step in range(11):
        age = step/11
        phases.append((side * (.12 + .35 * (1-(1-age)**2)), 230 * (1-age)))
    for y in range(half):
        distances = [hypot(x+.5-side/2, y+.5-side/2) for x in range(half)]
        row = bytearray()
        for radius, opacity in phases:
            pixels = []
            for distance in distances:
                d = distance - radius
                glow = bounded(.5 + thickness - abs(d), 0, 1)
                fill = max(glow, .25 if d < 0 else 0)
                pixels.append(palette[round(opacity * fill)])
            row.extend(b"".join(pixels))
            row.extend(b"".join(pixels[:mirror][::-1]))
        data[y*stride:(y+1)*stride] = row
        yy = side-1-y
        if yy != y:
            data[yy*stride:(yy+1)*stride] = row
    pam(path, side*11, side, data)


# Only the editor's five speeds have a bounded common denominator. Keep the
# previous ASS clock for other valid, hand-authored project rates.
_CAPTION_SPEEDS = {.5, 1, 1.5, 2, 4}


def _caption_clock(cuts, fps, frames):
    """First CFR frame on or after each endpoint in exact decimal project time."""
    def first(t):
        return min(frames, ceil(t * fps))

    clock, offset = [], Fraction(0)
    for c in cuts:
        a, b, rate = (Fraction(str(v)) for v in (c.start, c.end, c.rate))
        stop = offset + (b - a) / rate
        clock.append((a, rate, offset, first(offset), first(stop)))
        offset = stop
    return clock


def captions(path, rows, cuts, w, h, fps, frames):
    def stamp(t):
        return f"{t//360000}:{(t//6000)%60:02d}:{(t//100)%60:02d}.{t%100:02d}"
    size = max(11, round(min(w, h) * .048))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{size},&H00FFFFFF,&H00FFFFFF,&H400D0911,&H80000000,-1,0,0,0,100,100,0,0,3,{max(2, size//5)},0,2,{w//20},{w//20},{h//16},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    # Graph.compose passes the output CFR lattice (PTS N in 1/fps). In a
    # supported clock at <=60 fps choose a centisecond strictly between
    # consecutive sample times, not the nearest centisecond to the SRT time.
    # For frame zero, libass accepts 0. For n>0 this integer formula picks
    # the last centisecond before n/fps; it is > (n-1)/fps even at 60 fps.
    clock = (_caption_clock(cuts, fps, frames)
             if type(fps) is int and 1 <= fps <= 60 and
             all(c.rate in _CAPTION_SPEEDS for c in cuts) else None)
    def edge(n):
        return max(0, (100 * n - 1) // fps)

    # Render edits have validated, non-overlapping cuts in source order.
    ends = [c.end for c in cuts]
    escape = str.maketrans({"\\":"＼", "{":"｛", "}":"｝"})
    for start, end, raw in rows:
        # Do not let subtitle data add ASS overrides or extra Dialogue records.
        text = r"\N".join(raw.translate(escape).splitlines())
        if clock is not None:
            start_exact, end_exact = Fraction(str(start)), Fraction(str(end))
        i = bisect_right(ends, start)
        while i < len(cuts) and cuts[i].start < end:
            c = cuts[i]
            a, b = max(c.start, start), min(c.end, end)
            if b > a:
                if clock is not None:
                    ca, rate, offset, first, last = clock[i]
                    if a != c.start:
                        first = min(frames, ceil((offset + (start_exact - ca) / rate) * fps))
                    if b != c.end:
                        last = min(frames, ceil((offset + (end_exact - ca) / rate) * fps))
                    x, y = edge(first), edge(last)
                else:
                    x, y = round(c.position(a) * 100), round(c.position(b) * 100)
                if x < y:
                    lines.append(f"Dialogue: 0,{stamp(x)},{stamp(y)},Default,,0,0,0,,{text}\n")
            i += 1
    path.write_text(header + "".join(lines), encoding="utf-8")
    return bool(lines)
