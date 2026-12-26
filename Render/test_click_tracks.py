"""Only the click-only render may omit the unused cursor track."""
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from motion import Cut, Motion, Zoom, click_tracks, cursor_tracks
from render import Graph


def cuts_of(spans):
    cuts, offset = [], 0.
    for begin, end, rate in spans:
        cut = Cut(begin, end, rate, offset)
        cuts.append(cut)
        offset = cut.stop
    return cuts


class ClickTracks(unittest.TestCase):
    def test_exact_halo_and_age_at_mixed_cuts(self):
        rng = random.Random(9021)
        spans = [(0., .5, 1), (.5, 1.2, 1), (1.4, 2.3, 2),
                 (2.3, 2.6, .5), (2.61, 3.4, 1.5), (3.5, 4, 4)]
        cuts = cuts_of(spans)
        zooms = [Zoom(.3, 2.21, .3, .7, 1.75), Zoom(1.9, 3.8, .8, .2, 2.2)]
        events = [(i/120, rng.random(), rng.random(),
                   ["drag", "move", "hide", "click", "down", "mousedown", "up"][i % 7])
                  for i in range(480) if not 120 <= i <= 146]
        # Exact same-time ordering, touching split/genuine gap/rate boundaries.
        events.extend([(.49, .3, .6, "click"), (.5, .4, .5, "down"),
                       (.5, .8, .2, "mousedown"), (1.2, .1, .2, "click"),
                       (1.39, .2, .3, "click"), (1.4, .6, .4, "hide"),
                       (2.3, .1, .8, "click")])
        events.sort(key=lambda e: e[0])
        for fps in (15, 24, 30, 60):
            m = Motion(cuts, zooms, fps)
            frames = round(cuts[-1].stop*fps)
            for continuous in (False, True):
                with self.subTest(fps=fps, continuous=continuous):
                    got = click_tracks(events, cuts, m, frames, 960, 540,
                                       continuous_splits=continuous)
                    for smooth in (0, .45, 1):
                        full = cursor_tracks(events, cuts, m, frames, 960, 540, smooth,
                                             continuous_splits=continuous)
                        self.assertEqual(got, full[1:])
                    self.assertGreater(sum(x > -9000 for x, _ in got[0]), 0)

    def test_no_events_or_active_clicks(self):
        cuts = cuts_of([(0, .004, 4), (.012, .32, 1), (.32, .8, 1)])
        for fps in (15, 30, 60):
            motion = Motion(cuts, [], fps)
            frames = round(cuts[-1].stop*fps)
            for points in ([], [(0, .5, .5, "move"), (.3, .5, .5, "hide")]):
                got = click_tracks(points, cuts, motion, frames, 320, 180)
                self.assertEqual(got, ([(-10000., -10000.)]*frames, [0]*frames))
                self.assertEqual(got, cursor_tracks(points, cuts, motion, frames, 320, 180, .45)[1:])

    def test_renderer_admits_only_click_only_and_keeps_validation(self):
        cuts = cuts_of([(0, 1, 1)])
        m = Motion(cuts, [], 30)
        points = [(0.1, .35, .55, "click"), (.35, .5, .6, "move")]
        for visible, clicks in ((False, True), (True, False), (True, True), (False, False)):
            with self.subTest(visible=visible, clicks=clicks), TemporaryDirectory() as temp:
                graph = Graph(Path(temp), 30, cuts)
                with patch("render.cursor_tracks", wraps=cursor_tracks) as full, patch("render.click_tracks", wraps=click_tracks) as halo:
                    out = graph.pointer({"showCursor":visible, "showClicks":clicks}, points, m, 320, 180, 180)
                self.assertEqual(full.call_count, int(visible))
                self.assertEqual(halo.call_count, int(clicks and not visible))
                self.assertEqual((Path(temp)/"arrow.pam").exists(), visible)
                self.assertEqual((Path(temp)/"ring.pam").exists(), clicks)
                self.assertEqual(out, "mouse" if visible else "glow" if clicks else "content")
        with TemporaryDirectory() as temp:
            graph = Graph(Path(temp), 30, cuts)
            with self.assertRaisesRegex(ValueError, "cursorSmoothing"):
                graph.pointer({"showCursor":False, "showClicks":True, "cursorSmoothing":2}, points, m, 320, 180, 180)
            self.assertFalse(list(Path(temp).iterdir()))


if __name__ == "__main__":
    unittest.main()
