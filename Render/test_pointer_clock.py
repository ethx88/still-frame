"""Half-open output-frame selection for the cursor and click compositor."""
import math
import random
import unittest
from fractions import Fraction

from motion import Motion, _cut_end_frames, cursor_tracks
from render import edits


def make_cuts(rows):
    project = {"segments": [dict(start=a, end=b, rate=r) for a, b, r in rows]}
    return edits(project, rows[-1][1])[0]


def expected_ends(rows, fps):
    durations = [(Fraction(str(b)) - Fraction(str(a))) / Fraction(str(r)) for a, b, r in rows]
    elapsed = Fraction()
    for duration in durations[:-1]:
        elapsed += duration
        yield math.ceil(fps * elapsed)


class PointerClockTests(unittest.TestCase):
    @staticmethod
    def tracks(fps, first_end, click_time):
        cuts = make_cuts([(0, first_end, 1), (1.2, 2.8, 2), (3, 3.6, .5), (4, 4.8, 1)])
        points = [(3.5, .25, .5, 'move'), (click_time, .25, .5, 'click'),
                  (4, .75, .5, 'move'), (4.2, .75, .5, 'click')]
        return cursor_tracks(points, cuts, Motion(cuts, [], fps), round(cuts[-1].stop * fps), 960, 540, .45)

    def test_boundary_switches_cursor_and_dismisses_old_ring(self):
        for fps in (15, 30, 60):
            for at in (3.55, 3.6):
                with self.subTest(fps=fps, click=at):
                    pointer, halo, _ = self.tracks(fps, .8, at)
                    first = fps * 14 // 5
                    self.assertEqual(pointer[first - 1:first + 2], [(240, 270), (720, 270), (720, 270)])
                    self.assertEqual(halo[first:first + 2], [(-10000, -10000)] * 2)
                    later = fps * 3
                    self.assertEqual(halo[later], (720, 270))

    def test_boundary_is_not_a_one_nanosecond_tolerance(self):
        for fps in (30, 60):
            first = fps * 14 // 5
            for end, x, ring in ((.799999999, 720, -10000), (.800000001, 240, 240)):
                with self.subTest(fps=fps, end=end):
                    pointer, halo, _ = self.tracks(fps, end, 3.55)
                    self.assertEqual((pointer[first][0], halo[first][0]), (x, ring))

    def test_sparse_smoothing_waits_for_move_or_click(self):
        for rate in (.5, 1, 2):
            cuts = make_cuts([(0, 1.4, rate)])
            first, arrival = round(42 / rate), round(60 / rate)
            for kind in ('move', 'click'):
                for smooth in (0, .8, 1):
                    with self.subTest(rate=rate, kind=kind, smooth=smooth):
                        points = [(.7, .25, .5, 'move'), (1., .75, .5, kind)]
                        pointer, halo, phase = cursor_tracks(
                            points, cuts, Motion(cuts, [], 60), arrival + 2, 960, 540, smooth)
                        self.assertEqual(pointer[first:arrival], [(240, 270)] * (arrival - first))
                        self.assertEqual(pointer[arrival], (720, 270))
                        self.assertEqual(halo[arrival - 1], (-10000, -10000))
                        self.assertEqual(halo[arrival], (720, 270) if kind == 'click' else (-10000, -10000))
                        self.assertEqual(phase[arrival], 0)

    def test_near_interpolation_and_dense_smoothing_remain_available(self):
        cuts = make_cuts([(0, 1, 1)])
        motion = Motion(cuts, [], 60)
        points = [(0, .25, .5, 'move'), (.1, .75, .5, 'move')]
        for smooth in (0, .8):
            pointer, _, _ = cursor_tracks(points, cuts, motion, 60, 960, 540, smooth)
            self.assertAlmostEqual(pointer[3][0], 480, places=7)
        points = [(i / 60, .5 + (.025 if i % 2 == 0 else -.025), .5, 'move') for i in range(60)]
        raw, _, _ = cursor_tracks(points, cuts, motion, 60, 960, 540, 0)
        filtered, _, _ = cursor_tracks(points, cuts, motion, 60, 960, 540, .8)
        self.assertAlmostEqual(abs(raw[20][0] - raw[21][0]), 48)
        self.assertLess(abs(filtered[20][0] - filtered[21][0]), 18)

    def test_exact_sum_with_fractional_frame_spans(self):
        # Individually these spans are 1/3 second. Together three of them
        # reach 1 second exactly, including at 59 fps. There is no epsilon.
        rows = [(0, .5, 1.5), (1, 1.5, 1.5), (2, 2.5, 1.5), (4, 5, 1)]
        for fps in (15, 24, 30, 59, 60):
            with self.subTest(fps=fps):
                actual = list(_cut_end_frames(make_cuts(rows), fps))
                self.assertEqual(actual, [math.ceil(Fraction(fps, 3)), math.ceil(Fraction(fps * 2, 3)), fps])

    def test_zero_frame_spans_are_skipped(self):
        rows = [(0, .02, 1), (.1, .11, 1), (.2, .5, 1)]
        cuts = make_cuts(rows)
        points = [(0, .25, .5, 'move'), (.1, .5, .5, 'click'), (.2, .75, .5, 'move')]
        self.assertEqual(list(_cut_end_frames(cuts, 30)), [1, 1])
        pointer, halo, _ = cursor_tracks(points, cuts, Motion(cuts, [], 30), 3, 960, 540, 0)
        self.assertEqual([x for x, _ in pointer], [240, 720, 720])
        self.assertEqual([x for x, _ in halo], [-10000] * 3)

    def test_mixed_rates_match_independent_exact_clock(self):
        rng = random.Random(432)
        rates = [.125, .5, .75, 1, 1.5, 2, 3, 4, 16, .333333333, 7.373692901]
        rows = [(i, round(i + rng.randrange(1, 9999) / 10000, 4), rng.choice(rates)) for i in range(500)]
        cuts = make_cuts(rows)
        for fps in (1, 15, 24, 30, 59, 60):
            with self.subTest(fps=fps):
                self.assertEqual(list(_cut_end_frames(cuts, fps)), list(expected_ends(rows, fps)))


if __name__ == '__main__':
    unittest.main()
