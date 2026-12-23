"""Guard automatic source-aspect sizing independently of saved sourceSize."""
from types import SimpleNamespace
import unittest

from render import dimensions


class DraftSize(unittest.TestCase):
    def size(self, aspect, source, preview, width=None, height=None, gif=False):
        args = SimpleNamespace(width=width, height=height, preview_job=preview)
        return dimensions({"aspect": aspect}, *source, args, gif)

    def test_legacy_auto_source_draft_has_standard_long_edge(self):
        for aspect in ("source", "original", "auto"):
            for source, expected in (
                ((320, 180), (960, 540)),
                ((180, 320), (540, 960)),
                ((333, 333), (960, 960)),
                ((4032, 3024), (960, 720)),
                ((3024, 4032), (720, 960)),
                ((2048, 64), (960, 64)),
                ((64, 2048), (64, 960)),
            ):
                with self.subTest(aspect=aspect, source=source):
                    self.assertEqual(self.size(aspect, source, True), expected)

    def test_automatic_full_size_export_and_gif_unchanged(self):
        for source, full, small in (
            ((320, 180), (1920, 1080), (960, 540)),
            ((180, 320), (1080, 1920), (540, 960)),
            ((2048, 64), (1920, 64), (960, 64)),
        ):
            with self.subTest(source=source):
                self.assertEqual(self.size("source", source, False), full)
                self.assertEqual(self.size("source", source, False, gif=True), small)
                self.assertEqual(self.size("source", source, True, gif=True), small)

    def test_explicit_sizes_and_non_source_defaults_unchanged(self):
        for preview in (False, True):
            self.assertEqual(self.size("source", (320, 180), preview, width=960), (960, 540))
            self.assertEqual(self.size("source", (180, 320), preview, height=960), (540, 960))
            self.assertEqual(self.size("source", (320, 180), preview, width=1280, height=720), (1280, 720))
            self.assertEqual(self.size("source", (320, 180), preview, width=1920), (1920, 1080))
            self.assertEqual(self.size("9:16", (320, 180), preview), (1080, 1920))
            self.assertEqual(self.size("4:5", (320, 180), preview, width=576, height=720), (576, 720))
            with self.assertRaises(ValueError):
                self.size("source", (2048, 64), preview, width=960)
            with self.assertRaises(ValueError):
                self.size("source", (320, 180), preview, width=959)


if __name__ == "__main__":
    unittest.main()
