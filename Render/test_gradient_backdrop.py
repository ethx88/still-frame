"""Independent scalar RGB backdrop parity, including the original fallback paths."""
import math
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from art import backdrop


def scalar(bg, width, height, sw, sh, radius, gradient=None, shadow=True):
    a = bytes.fromhex(bg[1:])
    b = bytes.fromhex(gradient[1:]) if gradient else None
    scale = min(1, 384 / max(width, height))
    w, h = max(2, round(width * scale)), max(2, round(height * scale))
    blur = min(width, height) * .033
    r = min(radius, sw / 2, sh / 2)
    result = bytearray(f"P6\n{w} {h}\n255\n".encode())
    for y in range(h):
        for x in range(w):
            factor = 1
            if shadow:
                dx = abs(((x + .5) / w - .5) * width) - sw / 2 + r
                dy = abs(((y + .5) / h - .5) * height - blur * .44) - sh / 2 + r
                edge = (math.hypot(dx, dy) if dx > 0 and dy > 0 else max(dx, dy)) - r
                factor = 1 - .36 * min(1, max(0, 1 - edge / (blur * 2))) ** 2
            if b:
                # Preserve order and half ties: no incremental addition,
                # rounded lookup table or alternative colour-space math.
                t = .5 * (x / (w - 1) + y / (h - 1))
                for left, right in zip(a, b):
                    result.append(round((left + (right - left) * t) * factor))
            else:
                for left in a:
                    result.append(round(left * factor))
    return bytes(result)


class GradientBackdrop(unittest.TestCase):
    def check(self, cases):
        with TemporaryDirectory() as d:
            p = Path(d) / "test.ppm"
            for case in cases:
                with self.subTest(case=case):
                    backdrop(p, *case)
                    self.assertEqual(p.read_bytes(), scalar(*case))

    def test_signed_delta_ties_and_equal_rgb(self):
        rows = []
        for a,b in [("#000000","#010101"),("#010101","#000000"),("#0000FF","#FFFFFF"),
                    ("#123456","#FEDCBA"),("#aBcDeF","#ABcdef"),("#FF0000","#0000FF")]:
            for w,h in [(2,2),(3,5),(9,6),(19,17)]:
                for shadow in (False,True):
                    rows.append((a,w,h,w*.7,h*.6,3.5,b,shadow))
        self.check(rows)

    def test_capped_landscape_portrait_square_and_fractional_geometry(self):
        rng = random.Random(156)
        rows = []
        for w,h in [(1920,1080),(1080,1920),(1440,1440),(3840,2160),
                    (371,404),(9,23),(991,83),(83,991)]:
            for shadow in (False,True):
                a = "#" + bytes(rng.randrange(256) for _ in range(3)).hex()
                b = "#" + bytes(rng.randrange(256) for _ in range(3)).hex()
                rows.append((a,w,h,w*rng.uniform(.4,1),h*rng.uniform(.4,1),
                             rng.choice([0,.5,12,72,2800]),b,shadow))
        self.check(rows)

    def test_non_gradient_and_legacy_direct_helper(self):
        self.check([("#19253D",640,360,512,288,16,None,True),
                    ("#19253D",640,360,512,288,16,None,False),
                    ("#ff0000",13,11,3,3,.5,"",True),
                    ("#00",20,20,10,10,0,"#12",True),
                    ("#ff",12,15,8,9,2,"#aabbcc",False),
                    ("#aabbcc",0,15,0,9,2,"#112233",False)])


if __name__ == "__main__":
    unittest.main()
