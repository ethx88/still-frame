"""Version guard shared by setup and the saved launcher, with no real capture."""
import os
from pathlib import Path
import subprocess as sp
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import session


class NshStartupTests(unittest.TestCase):
    def test_accepts_supported_release_range(self):
        for banner in ("nsh 0.9.0 (24aaed6)", "nsh 0.9.5\n", "nsh 0.9.20+build"):
            with self.subTest(banner=banner), patch.object(session.sp, "check_output", return_value=banner) as probe:
                session.require_nsh_version("/chosen/nsh")
                self.assertEqual(probe.call_args.args[0], ["/chosen/nsh", "--version"])
                self.assertEqual(probe.call_args.kwargs["timeout"], 5)
                self.assertEqual(probe.call_args.kwargs["stderr"], sp.DEVNULL)

    def test_out_of_range_output_keeps_only_numeric_version(self):
        for version in ("0.8.5", "0.10.0", "1.0.0"):
            banner = f"nsh {version} (/private/project token=fixture)"
            with self.subTest(version=version), patch.object(session.sp, "check_output", return_value=banner):
                with self.assertRaises(session.LaunchError) as err:
                    session.require_nsh_version("/private/binary/nsh")
                text = str(err.exception)
                self.assertIn(version, text)
                self.assertIn("0.9.x", text)
                self.assertIn("docs/SETUP.md", text)
                self.assertNotIn("/private", text)
                self.assertNotIn("token=", text)

    def test_unrecognized_build_or_tool(self):
        for banner in ("", "sh 0.9.0", "nsh 0.9.0-rc.1", "nsh 00.09.0", "/private/secret"):
            with self.subTest(banner=banner), patch.object(session.sp, "check_output", return_value=banner):
                with self.assertRaisesRegex(session.LaunchError, "Không nhận diện") as err:
                    session.require_nsh_version("/private/binary/nsh")
                self.assertNotIn("/private", str(err.exception))

    def test_probe_failures_never_include_tool_output(self):
        for fault in (FileNotFoundError("/private/nsh"), PermissionError("/private/nsh"),
                      sp.CalledProcessError(2, "/private/nsh", "token=fixture"),
                      sp.TimeoutExpired("/private/nsh", 5)):
            with self.subTest(fault=fault), patch.object(session.sp, "check_output", side_effect=fault):
                with self.assertRaisesRegex(session.LaunchError, "Không đọc được phiên bản") as err:
                    session.require_nsh_version("/private/nsh")
                self.assertNotIn("/private", str(err.exception))
                self.assertNotIn("token=", str(err.exception))

    def assert_stopped(self, executable_exists, version, message):
        with patch.object(session.os, "access", return_value=executable_exists), \
             patch.object(session.sp, "check_output", return_value=version) as probe, \
             patch.object(session, "app_command") as pack, \
             patch.object(session.tempfile, "TemporaryDirectory") as temp, \
             patch.object(session.sp, "Popen") as bridge, patch.object(session.os, "umask") as umask:
            before = dict(os.environ)
            with self.assertRaisesRegex(session.LaunchError, message):
                session.launch(Path("/not-used"), {"nsh": "/private/saved/nsh"})
            self.assertEqual(dict(os.environ), before)
            self.assertEqual(probe.call_count, int(executable_exists))
            for held in (pack, temp, bridge, umask):
                held.assert_not_called()

    def test_launch_stops_before_side_effects_if_saved_cli_changed(self):
        self.assert_stopped(True, "nsh 0.10.0 (138a434)", r"0\.10\.0")

    def test_launcher_stops_if_saved_cli_is_missing_without_a_fallback(self):
        self.assert_stopped(False, "not invoked", "Thiếu nsh")


if __name__ == "__main__":
    unittest.main()
