"""Exact scalar-reference parity for the static visible cursor polygon."""
from math import hypot
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import art


def scalar(side):
    # Deliberately per-pixel/per-edge; do not share the optimized row
    # classification or projected dot terms in the reference.
    poly = [(3, 2), (4, 26), (10, 20), (15, 30), (20, 27.5), (15, 18), (24, 18)]
    packed = bytearray((
        f"P7\nWIDTH {side}\nHEIGHT {side}\nDEPTH 4\n"
        "MAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n"
    ).encode("ascii"))
    scale = side / 32
    for j in range(side):
        y = (j+.5) / scale
        for i in range(side):
            x = (i+.5) / scale
            inside, distance = False, 40.
            for (x1,y1),(x2,y2) in zip(poly,poly[1:]+poly[:1]):
                dx,dy = x2-x1,y2-y1
                if (y1 > y) != (y2 > y) and x < x1+(y-y1)*dx/dy:
                    inside = not inside
                p = min(1,max(0,((x-x1)*dx+(y-y1)*dy)/(dx*dx+dy*dy)))
                distance = min(distance,hypot(x-x1-dx*p,y-y1-dy*p))
            signed = distance if inside else -distance
            fill = min(1,max(0,.5+(signed-.55)*scale))
            alpha = min(1,max(0,.5+(signed+1.35)*scale))
            gray = round(255-fill*239)
            packed.extend((gray,gray,gray,round(255*alpha)))
    return bytes(packed)


class ArrowRasterTests(unittest.TestCase):
    def compare(self, sizes):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"cursor.pam"
            for side in sizes:
                with self.subTest(side=side):
                    art.arrow(path,side)
                    self.assertEqual(path.read_bytes(),scalar(side))

    def test_exact_rgba_header_and_full_asset_at_representative_sizes(self):
        self.compare((12,40,78,156,256))

    def test_scanline_crossings_vertices_odd_centers_and_empty_helper(self):
        # These include half-pixel sample alignments with polygon edges and
        # the 27.5 endpoint, plus conceptual direct odd/empty helper cases.
        self.compare((-1,0,1,3,11,31,32,33,64,65,95,127,255))


if __name__=="__main__":
    unittest.main()
