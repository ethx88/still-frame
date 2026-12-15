"""Keep camera-off recovery narrower than media and output validation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import render


class MissingCameraTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.parent = Path(work.name).resolve()
        self.root = self.parent / "project"
        self.root.mkdir()
        self.project = self.root / "project.json"
        self.output = self.root / "export.mp4"
        self.screen = self.root / "screen.mov"
        self.screen.write_bytes(b"test marker, not a decodable recording")
        self.camera = self.root / "camera.mov"
        self.settings = {"screen": self.screen.name, "camera": self.camera.name,
                         "style": {"showCamera": False}}

    def assert_rejected_before_probe(self, error):
        self.project.write_text(json.dumps(self.settings))
        with patch.object(render, "probe") as probe:
            with self.assertRaisesRegex(ValueError, error):
                render.render(SimpleNamespace(project=self.project, output=self.output))
            probe.assert_not_called()

    def test_only_canonical_absence_and_strict_false_allow_omission(self):
        omit = lambda: render.omit_missing_camera(self.root, self.settings, self.settings["style"])
        self.assertEqual(omit(), self.camera)
        for setting in ({}, {"showCamera": True}, {"showCamera": None}, {"showCamera": 0}):
            self.settings["style"] = setting
            self.assertIsNone(omit())
            self.assert_rejected_before_probe("Missing or external project asset: camera.mov")
        self.settings["style"] = {"showCamera": False}
        self.camera.mkdir()
        self.assertIsNone(omit())
        self.assert_rejected_before_probe("Missing or external project asset: camera.mov")
        self.camera.rmdir()
        self.camera.write_bytes(b"not a video")
        self.assertIsNone(omit())

    def test_other_missing_assets_still_fail_when_camera_is_off(self):
        for kind, name in (("mic", "mic.m4a"), ("events", "events.json")):
            self.settings[kind] = name
            self.assert_rejected_before_probe("Missing or external project asset: " + name)
            self.settings.pop(kind)
        self.screen.unlink()
        self.assert_rejected_before_probe("Missing or external project asset: screen.mov")

    def test_invalid_or_external_camera_rejected_before_media_is_read(self):
        trap = self.parent / "synthetic-outside.mov"
        trap.write_bytes(b"untouched sentinel, do not probe")
        for ref, error in ((str(trap), "relative project path"), ("../synthetic-outside.mov", "external project asset"),
                           ("sub/../camera.mov", "Missing or external project asset"), ("", "relative project path")):
            self.settings["camera"] = ref
            self.assert_rejected_before_probe(error)
        self.settings["camera"] = self.camera.name
        for target in (trap, self.parent / "outside-missing.mov", self.root / "inside-missing.mov"):
            self.camera.symlink_to(target)
            self.assert_rejected_before_probe("Missing or external project asset: camera.mov")
            self.camera.unlink()
        self.assertEqual(trap.read_bytes(), b"untouched sentinel, do not probe")

    def test_output_alias_cannot_replace_absent_camera(self):
        self.output.symlink_to(self.camera)
        self.assert_rejected_before_probe("Cannot replace an original asset or symlink")
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(self.camera.exists())


if __name__ == "__main__":
    unittest.main()

