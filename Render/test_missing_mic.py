"""A deliberate 0% mic on a copied project is optional only when absent."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import render


class MissingMic(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        parent = Path(work.name).resolve()
        self.root = parent / "project"
        self.root.mkdir()
        self.screen = self.root / "screen.mov"
        self.screen.write_bytes(b"unchanged synth screen sentinel")
        self.mic = self.root / "mic.m4a"
        self.project = self.root / "project.json"
        self.output = self.root / "output.mp4"
        self.model = dict(screen="screen.mov", mic="mic.m4a", style={"micVolume": 0})

    def omit(self):
        return render.omit_missing_muted_mic(self.root, self.model, self.model["style"])

    def validate(self, expected_error):
        self.project.write_text(json.dumps(self.model))
        with patch.object(render, "probe") as probe:
            with self.assertRaisesRegex(ValueError, expected_error):
                render.render(SimpleNamespace(project=self.project, output=self.output))
            probe.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_absence_requires_canonical_name_and_exact_numeric_zero(self):
        self.assertEqual(self.omit(), self.mic)
        for zero in (0, 0.0, -0.0):
            self.model["style"]["micVolume"] = zero
            self.assertEqual(self.omit(), self.mic)
        for gain in (.00001, 2, None, False, "0", -1):
            self.model["style"]["micVolume"] = gain
            self.assertIsNone(self.omit())
            self.validate("Missing or external project asset: mic.m4a")
        self.model["style"] = {}
        self.assertIsNone(self.omit())
        self.validate("Missing or external project asset: mic.m4a")
        self.model["style"]["micVolume"] = 0
        for name in ("other.m4a", "./mic.m4a", "audio/../mic.m4a", str(self.mic)):
            self.model["mic"] = name
            self.assertIsNone(self.omit())
            self.validate("relative project path|Missing or external project asset")

    def test_present_mic_remains_subject_to_asset_and_stream_validation(self):
        for value in ("directory", "dangling"):
            if value == "directory":
                self.mic.mkdir()
            else:
                self.mic.symlink_to(self.root / "absent-synthetic.m4a")
            self.assertIsNone(self.omit())
            self.validate("Missing or external project asset: mic.m4a")
            self.mic.rmdir() if value == "directory" else self.mic.unlink()
        self.mic.write_bytes(b"invalid test media")
        self.assertIsNone(self.omit())
        self.project.write_text(json.dumps(self.model))
        with patch.object(render, "probe", side_effect=[
            ({"video": {}}, "2"), ({"video": {}}, "2")
        ]) as probe:
            with self.assertRaisesRegex(ValueError, "mic has no audio stream"):
                render.render(SimpleNamespace(project=self.project, output=self.output))
            self.assertEqual([p.args[0] for p in probe.call_args_list], [self.screen, self.mic])

    def test_other_assets_still_fail_and_mic_name_is_reserved(self):
        self.model["camera"] = "camera.mov"
        self.validate("Missing or external project asset: camera.mov")
        del self.model["camera"]
        self.model["events"] = "events.json"
        self.validate("Missing or external project asset: events.json")
        del self.model["events"]
        self.output.symlink_to(self.mic)
        self.validate("Cannot replace an original asset or symlink")
        self.assertTrue(self.output.is_symlink())
        self.output.unlink()
        self.screen.unlink()
        self.validate("Missing or external project asset: screen.mov")


if __name__ == "__main__":
    unittest.main()
