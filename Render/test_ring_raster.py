"""Byte-level regression for static click highlight PAM age tiles."""
from math import hypot
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import art


def scalar(side, color):
    """Reference each pixel and age independently, not via mirroring."""
    rgb = bytes.fromhex(color[1:])
    header = (
        f"P7\nWIDTH {side*11}\nHEIGHT {side}\nDEPTH 4\n"
        "MAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n"
    ).encode("ascii")
    result = bytearray(header)
    for y in range(side):
        for step in range(11):
            age = step / 11
            radius = side * (.12 + .35 * (1 - (1-age)**2))
            for x in range(side):
                d = hypot(x+.5-side/2, y+.5-side/2) - radius
                glow = min(1, max(0, .5 + max(1, side*.026) - abs(d)))
                fill = max(glow, .25 if d < 0 else 0)
                result.extend(rgb)
                result.append(round(230 * (1-age) * fill))
    return bytes(result)


class RingRasterTests(unittest.TestCase):
    def test_full_pam_against_scalar_even_odd_colors_and_edges(self):
        cases = (
            (0, "#3CC8FF"), (1, "#FF00FF"), (3, "#010203"),
            (24, "#000000"), (25, "#FFFFFF"), (78, "#3CC8FF"),
            (155, "#FBBF24"), (156, "#123456"), (256, "#FF00FF"),
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ring.pam"
            for side, color in cases:
                with self.subTest(side=side, color=color):
                    art.rings(path, side, color)
                    self.assertEqual(path.read_bytes(), scalar(side, color))

    def test_radial_field_computed_once_for_quadrant_not_each_age(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ring.pam"
            for side in (24, 25, 78, 79, 256):
                with self.subTest(side=side):
                    with patch.object(art, "hypot", wraps=hypot) as distance:
                        art.rings(path, side)
                    half = (side+1)//2
                    self.assertEqual(distance.call_count, half*half)


if __name__ == "__main__":
    unittest.main()
