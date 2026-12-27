"""Exact row-constant shadow span, without changing the original raster."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import random
import unittest

import art
from test_gradient_backdrop import scalar


class SolidShadowSpan(unittest.TestCase):
    def check(self, case, admitted=None):
        with TemporaryDirectory() as d:
            p = Path(d) / "solid.ppm"
            with patch.object(art, "_solid_shadow_span", wraps=art._solid_shadow_span) as span:
                art.backdrop(p, *case)
                self.assertEqual(p.read_bytes(), scalar(*case), case)
                if admitted is not None:
                    self.assertEqual(bool(span.call_count), admitted, case)
                return bool(span.call_count)

    def test_actual_geometry_and_channel_rounding(self):
        cases = [
            ("#19253D",1920,1080,1612,906,16,None,True),
            ("#3D2741",3840,2160,3224,1814,32,None,True),
            ("#19253D",1080,1920,906,510,16,None,True),
            ("#734E36",1080,1920,906,1612,24,None,True),
            ("#43586E",1440,1440,1208,678,16,None,True),
            ("#19253D",960,540,806,452,0,None,True),
            ("#010101",101,67,95,51,0,None,True),
            ("#FFFFFF",151,103,132,72,.5,None,True),
            ("#000000",37,39,36,38,1,None,True),
        ]
        for c in cases:
            with self.subTest(c=c):
                self.check(c, True)

    def test_center_threshold_and_fractional_odd_rows(self):
        rows = [("#123456",20,19,10,17,0,None,True),
                ("#123456",20,19,8.9,17,0,None,True),
                ("#01FF02",31,33,30,26,3.5,None,True),
                ("#Aa01fF",22.5,19.75,17.25,14.125,.5,None,True)]
        for c,expect in zip(rows,(True,False,True,True)):
            with self.subTest(c=c):
                self.check(c,expect)

    def test_random_geometry_preserves_full_scalar(self):
        rng=random.Random(159)
        admitted=0
        for _ in range(60):
            w,h=rng.randint(5,101),rng.randint(5,101)
            sw=w*rng.uniform(.3,1);sh=h*rng.uniform(.3,1)
            radius=rng.choice([0,.5,2.5,7.25,18])
            color="#" + bytes(rng.randrange(256) for _ in range(3)).hex()
            admitted+=self.check((color,w,h,sw,sh,radius,None,True))
        self.assertGreater(admitted,10)
        self.assertLess(admitted,50)

    def test_subnormal_blur_underflow_preserves_original_exception(self):
        with TemporaryDirectory() as d:
            target=Path(d)/"underflow.ppm"
            with patch.object(art,"_solid_shadow_span",wraps=art._solid_shadow_span) as span:
                with self.assertRaisesRegex(ZeroDivisionError,"float division by zero"):
                    art.backdrop(target,"#19253D",20,5e-324,20,5e-324,0,None,True)
                self.assertEqual(target.read_bytes(), b"P6\n20 2\n255\n")
                self.assertFalse(span.called)
        # A positive subnormal blur is still mathematically valid.
        self.check(("#19253D",20,1e-320,20,1e-320,0,None,True),True)

    def test_legacy_and_unselected_path(self):
        cases=[
            ("#19253D",17,19,16,17,1,None,False),
            ("#19253D",17,19,16,17,1,"#6357A9",True),
            ("#19253D",17,19,16,17,1,"#6357A9",False),
            ("#19253D",19,17,16,15,1,"",True),
            ("#00",19,17,16,15,1,None,True),
            ("#0011",19,17,16,15,1,None,True),
            ("#19253D",20,20,5,17,1,None,True),
            ("#19253D",20,20,17,17,10,None,True),
            ("#19253D",20,20,17,17,-1,None,True),
            ("#19253D",20,20,0,17,0,None,True),
            ("#19253D",20,20,25,17,1,None,True),
            ("#19253D",20,20,17,25,1,None,True),
            ("#19253D",5000,15,4100,12,1,None,True),
            ("#19253D",2,2,2,2,0,None,True),
            ("#19253D",19,17,16,15,1,None,1),
        ]
        for c in cases:
            with self.subTest(c=c):
                self.check(c,False)


if __name__ == "__main__":
    unittest.main()
