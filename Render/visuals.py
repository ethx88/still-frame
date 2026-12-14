"""Screen-local masks, framing and color effects for Stillframe.

All mask geometry belongs to the original video, not the canvas. Compositing
before zooming avoids a second, approximate camera transform for redactions.
"""
from dataclasses import dataclass
import math
import re

from motion import number, tree
from tracked import Track


def color(value, key):
    if not isinstance(value, str) or not re.fullmatch(r"#[A-Fa-f0-9]{6}", value):
        raise ValueError(f"{key} must be #RRGGBB.")
    return value


def validate_style(style):
    color(style.get("background", "#19253D"), "background")
    color(style.get("borderColor", "#FFFFFF"), "borderColor")
    color(style.get("clickColor", "#3CC8FF"), "clickColor")
    if style.get("backgroundGradient") is not None:
        color(style["backgroundGradient"], "backgroundGradient")
    if type(style.get("shadow", True)) is not bool:
        raise ValueError("shadow must be boolean.")
    if style.get("effect", "none") not in ("none", "mono", "warm"):
        raise ValueError("Unknown screen effect.")


def unit(value, key):
    if type(value) not in (float, int) or not 0 <= value <= 1:
        raise ValueError(f"mask.{key} must be in [0, 1].")
    return float(value)


@dataclass(frozen=True)
class Mask:
    start: float
    end: float
    kind: str
    color: str
    strength: float
    x: float
    y: float
    width: float
    height: float
    tracking: Track = None

    def rect(self, width, height):
        # Round outwards to chroma boundaries. Two extra source pixels on
        # solid boxes prevent the resize kernel from sampling an exposed edge.
        guard = 2 if self.kind == "solid" else 0

        def extent(origin, size, span):
            lo = max(0, 2 * math.floor(origin * span / 2) - guard)
            hi = min(span, 2 * math.ceil((origin + size) * span / 2) + guard)
            return lo, hi - lo

        x, w = extent(self.x, self.width, width)
        y, h = extent(self.y, self.height, height)
        return x, y, w, h

    def box(self, width, height, enable):
        x, y, w, h = self.rect(width, height)
        thickness = "fill"
        if self.kind == "highlight":
            stroke = min(width, height) * (.003 + .012 * self.strength)
            thickness = str(max(1, min(round(stroke), min(w, h) // 2)))
        return (f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x{self.color[1:]}:"
                f"t={thickness}:enable='{enable}'")

    def active(self, cuts, fps):
        """Intervals in output frames, merged across adjacent kept clips."""
        windows = []
        for cut in cuts:
            a, b = max(self.start, cut.start), min(self.end, cut.end)
            if a >= b:
                continue
            start = cut.position(a) * fps
            stop = cut.position(b) * fps
            # For opaque covers include any frame touching the protected span.
            # A one-frame sliver is preferable to revealing text at a cut.
            first = math.floor(start + 1e-8) if self.kind == "solid" else math.ceil(start - 1e-8)
            last = math.ceil(stop - 1e-8)
            if first >= last:
                continue
            if windows and first <= windows[-1][1]:
                windows[-1] = (windows[-1][0], last)
            else:
                windows.append((first, last))
        if not windows:
            return None
        rows = [(0, "0")] if windows[0][0] else []
        for a, b in windows:
            rows.extend([(a, "1"), (b, "0")])
        return tree(rows, f"round(t*{fps})")


def parse_masks(spans):
    result = []
    tracks = samples = 0
    for a, b, item in spans:
        if len(result) >= 64:
            raise ValueError("Keep at most 64 masks.")
        kind = item["kind"]
        if kind not in ("solid", "highlight", "blur"):
            raise ValueError("Unknown mask kind.")
        fallback = "#FBBF24" if kind == "highlight" else "#111827"
        paint = color(item.get("color", fallback), "mask.color")
        weight = unit(item.get("strength", .7), "strength")
        x, y, w, h = [unit(item[k], k) for k in ("x", "y", "width", "height")]
        if (x >= 1 or y >= 1 or x+w <= x or y+h <= y or
                x+w > 1+1e-9 or y+h > 1+1e-9):
            raise ValueError("Mask is empty or extends outside the source.")
        tracking = None
        if "tracking" in item:
            tracking = Track(item["tracking"], a, b, w, h)
            tracks += 1
            samples += len(tracking.times)
            if tracks > 8 or samples > 18001:
                raise ValueError("Keep at most 8 tracked masks and 18001 total keyframes.")
        result.append(Mask(a, b, kind, paint, weight, x, y, w, h, tracking))
    return result


def source_covers(masks, stream):
    """Apply solid edits on the 60 Hz source clock before frame retiming.

    A second pass on kept-clock frames handles the opposite rounding direction
    when a cut or speed adjustment lands partway through a display frame.
    """
    result = []
    for m in masks:
        if m.kind != "solid" or m.tracking:
            continue
        begin = math.floor(m.start*60 + 1e-8)
        stop = max(begin+1, math.ceil(m.end*60 - 1e-8))
        active = f"gte(round(t*60),{begin})*lt(round(t*60),{stop})"
        result.append("," + m.box(stream["width"], stream["height"], active))
    return "".join(result)


def apply(graph, src, style, width, height):
    initial, blur, final = [], [], []
    effect = style.get("effect", "none")
    if effect == "mono":
        initial.append("lutyuv=u=128:v=128")
    elif effect == "warm":
        initial.append("lutyuv=u='clip(val-11,16,240)':v='clip(val+7,16,240)'")
    boxes = []
    for m in graph.masks:
        enabled = m.active(graph.cuts, graph.fps)
        if not enabled:
            continue
        if m.kind == "blur":
            blur.append((m, enabled))
        elif m.kind == "solid":
            boxes.append(m.box(width, height, enabled))
        else:
            final.append(m.box(width, height, enabled))
    if not (initial or blur or boxes or final):
        return src
    # Suppress covered content before any spatial mixing, then redraw the
    # opaque color over overlapping blur and highlight treatments.
    if blur:
        initial += boxes
    if initial:
        graph.add(f"[{src}]" + ",".join(initial) + "[graded]")
        src = "graded"
    for i, (m, enabled) in enumerate(blur):
        x, y, w, h = m.rect(width, height)
        sigma = number(min(65, max(1.0, min(width, height) * .048 * m.strength)))
        graph.add(f"[{src}]split=2[clean{i}][local{i}]")
        graph.add(f"[local{i}]crop={w}:{h}:{x}:{y},"
                  f"gblur=sigma={sigma}:steps=2:enable='{enabled}'[patch{i}]")
        graph.add(f"[clean{i}][patch{i}]overlay={x}:{y}:enable='{enabled}'[blurred{i}]")
        src = f"blurred{i}"
    final += boxes
    if final:
        graph.add(f"[{src}]" + ",".join(final) + "[boxed]")
        src = "boxed"
    return src
