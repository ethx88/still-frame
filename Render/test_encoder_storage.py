"""Bounded FFmpeg diagnostics and export safety on a simulated full output volume.

Run python3 -B Render/test_encoder_storage.py. All fixtures are disposable.
Linux additionally exercises real muxer ENOSPC via a second tee output to
the kernel's /dev/full sink. No disk is filled or user project read.
"""
import contextlib
import errno
import io
import json
import os
from pathlib import Path
import stat
import subprocess as sp
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import render

MESSAGE = "Not enough storage to render. Free some space and try again."
CLI = Path(__file__).with_name("render.py").resolve()


class Diagnostics(unittest.TestCase):
    def test_only_an_explicit_output_failure_counts(self):
        dest = Path("some output.mp4")
        prefix = b"[out#0/mp4 @ 0xabc] "
        full = b"No space left on device"
        for reason, code in [(full, errno.ENOSPC), (b"Disk quota exceeded", errno.EDQUOT),
                             (b"Disc quota exceeded", errno.EDQUOT)]:
            for action in [b"Could not write header (incorrect codec parameters ?)",
                           b"Error writing trailer", b"Error closing file",
                           b"Error opening output some output.mp4"]:
                self.assertEqual(render.output_storage_errno(prefix + action + b": " + reason, dest), code)
            for tag in (b"vost#0:0/libx264", b"aost#0:1/aac", b"vost#0:0/gif"):
                line = b"[" + tag + b" @ 0xabc] Error submitting a packet to the muxer: " + reason
                self.assertEqual(render.output_storage_errno(line, dest), code)
        for line in [full, b"Error reading file: " + full, prefix + b"Title: " + full,
                     b"[in#0/mp4 @ 0xabc] Error closing file: " + full,
                     prefix + b"Error opening output other.mp4: " + full,
                     prefix + b"Error closing file: No space left on device.mp4",
                     prefix + b"Error writing trailer: Invalid argument", b"Task finished with error code: -28"]:
            self.assertIsNone(render.output_storage_errno(line, dest), line)

    def test_two_pipes_large_records_bounded_tail_and_split_diagnostic(self):
        script = r"""
import sys
err, out = sys.stderr.buffer, sys.stdout.buffer
err.write(b'a' * 1000000 + b'[out#0/gif @ 0x111] Error closing file: No space left on device\n')
out.write(b'x' * 1000000 + b'\nframe=3\n')
out.flush()
err.write(b'[out#0/mp4 @ 0x123] Error writing trailer: Disk quo')
err.flush()
err.write(b'ta exceeded\n' + b'z' * 1000000)
"""
        progress = io.StringIO()
        with sp.Popen([sys.executable, "-B", "-c", script], stdout=sp.PIPE, stderr=sp.PIPE) as proc:
            with contextlib.redirect_stdout(progress):
                tail, reason = render.drain_encoder(proc, 10, Path("output.mp4"))
            self.assertEqual(proc.wait(timeout=5), 0)
        self.assertEqual(tail, b"z" * 2500)
        self.assertEqual(reason, errno.EDQUOT)
        self.assertEqual(json.loads(progress.getvalue()), {"progress": .3})


# The wrapper forwards normal encodes and seek verification unmodified.
# On fault it leaves a nonempty output in the real temporary directory.
WRAPPER = r"""
import os, sys, time, subprocess as sp
from pathlib import Path
args = sys.argv[1:]
ff = os.environ["SF_TEST_REAL_ENCODER"]
root = Path(os.environ["SF_TEST_ENCODER_DIR"])
if "-/filter_complex" not in args:
    os.execv(ff, [ff, *args])
dest = Path(args[-1]).resolve()
assert dest.parent == Path.cwd() and dest.parent.parent == root
assert dest.name in ("output.mp4", "output.gif") and dest.parent.name.startswith(".stillframe-")
fast = "-noaccurate_seek" in args
with (root/"attempts").open("a") as log:
    print("seek" if fast else "sequential", file=log)
mode = os.environ["SF_TEST_ENCODER_MODE"]
if mode == "full":
    args.pop()
    i = args.index("-movflags")
    del args[i:i+2]
    tee = "[f=mp4:flush_packets=1]output.mp4|[f=mpegts:flush_packets=1:onfail=abort]/dev/full"
    rc = sp.call([ff, *args, "-flags", "+global_header", "-f", "tee", tee])
    (root/"partial").write_text(str(dest.stat().st_size))
    sys.exit(rc)
if mode == "temporary-output-path":
    dest.write_bytes(b"partial output")
    print("Error opening output file " + str(dest) + ".", file=sys.stderr)
    # An input diagnostic is not the private generated output filename.
    print("Input diagnostic: " + str(root/"screen.mov"), file=sys.stderr)
    print("Other encoder diagnostic retained", file=sys.stderr)
    sys.exit(1)
if mode == "unavailable-encoder":
    assert args[args.index("-c:v")+1] == "libx264"
    args[args.index("-c:v")+1] = "stillframe_test_unavailable_encoder"
    os.execv(ff, [ff, *args])
if mode == "quota":
    dest.write_bytes(b"partial output")
    print("[out#0/mp4 @ 0xabc] Error writing trailer: Disk quota exceeded", file=sys.stderr)
    sys.exit(1)
if mode == "recover" and fast:
    dest.write_bytes(b"partial output")
    print("Error decoding packet. Input title: No space left on device", file=sys.stderr)
    sys.exit(228)
if mode == "cancel":
    dest.write_bytes(b"partial output")
    sys.stderr.buffer.write(b"diagnostic\n" * 70000)
    (root/"started").touch()
    time.sleep(30)
    sys.exit(1)
os.execv(ff, [ff, *args])
"""


class Storage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="stillframe-storage-")
        cls.addClassCleanup(folder.cleanup)
        cls.root = root = Path(folder.name).resolve()
        cls.source = root/"screen.mov"
        cls.project = root/"project.json"
        cls.output = root/"saved.mp4"
        cls.encoder = root/"encoder"
        cls.encoder.write_text("#!" + sys.executable + "\n" + WRAPPER)
        cls.encoder.chmod(0o700)
        cls.ffmpeg = render.binary("ffmpeg")
        sp.run([cls.ffmpeg, "-v", "error", "-f", "lavfi", "-i",
                "testsrc2=s=160x90:r=30:d=22", "-threads", "2", "-c:v", "libx264",
                "-g", "30", "-preset", "veryfast", cls.source], check=True, timeout=40)
        cls.project.write_text(json.dumps({
            "screen": "screen.mov", "duration": 22, "segments": [{"start": 20, "end": 21, "rate": 1}],
            "style": {"aspect": "source", "padding": 0, "cornerRadius": 0}
        }))
        cls.original = [p.read_bytes() for p in (cls.source, cls.project)]

    def setUp(self):
        self.output.write_bytes(b"previous output")
        (self.root/"attempts").write_text("")

    def tearDown(self):
        self.assertEqual([p.read_bytes() for p in (self.source, self.project)], self.original)
        self.assertFalse(list(self.root.glob(".stillframe-*")))

    def command(self, preview):
        return [sys.executable, "-B", str(CLI), "--project", str(self.project),
                "--output", str(self.output), "--width", "160", "--height", "90", "--fps", "30",
                "--quality", "draft", "--progress", *(["--preview-job"] if preview else [])]

    def environment(self, mode):
        return {**os.environ, "STILLFRAME_FFMPEG": str(self.encoder), "STILLFRAME_FAST_DRAFT": "1",
                "SF_TEST_REAL_ENCODER": self.ffmpeg, "SF_TEST_ENCODER_DIR": str(self.root),
                "SF_TEST_ENCODER_MODE": mode}

    def invoke(self, mode, preview):
        (self.root/"attempts").write_text("")
        result = sp.run(self.command(preview), env=self.environment(mode),
                        capture_output=True, text=True, timeout=45)
        attempts = (self.root/"attempts").read_text().splitlines()
        if mode in ("quota", "full"):
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stderr.strip(), MESSAGE)
            self.assertNotIn('"output"', result.stdout)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout.splitlines()[-1])["frames"], 30)
        return attempts

    def test_quota_never_falls_back_or_replaces_an_export(self):
        for preview, expected in ((False, "sequential"), (True, "seek")):
            self.assertEqual(self.invoke("quota", preview), [expected])
            self.assertEqual(self.output.read_bytes(), b"previous output")

    def test_python_storage_errors_are_sanitized_and_final(self):
        for code in (errno.ENOSPC, errno.EDQUOT):
            error = OSError(code, "simulated write", "private-output-path")
            with patch.object(sys, "argv", self.command(True)[2:]), \
                 patch.dict(os.environ, self.environment("ok")), \
                 patch.object(render, "encode", side_effect=error) as encode, \
                 contextlib.redirect_stderr(io.StringIO()) as log:
                self.assertEqual(render.main(), 1)
                self.assertEqual(log.getvalue().strip(), MESSAGE)
                self.assertEqual(encode.call_count, 1)
                self.assertGreater(encode.call_args.args[0].seek_seconds, 0)
                self.assertEqual(self.output.read_bytes(), b"previous output")

    def test_genuine_publication_blocker_is_path_free_and_never_retries(self):
        blocked = self.root/"output-name-is-a-directory.mp4"
        blocked.mkdir()
        for preview, action, attempt in ((False, "Export", "sequential"), (True, "Preview", "seek")):
            with self.subTest(action=action):
                (self.root/"attempts").write_text("")
                command = self.command(preview)
                command[command.index("--output")+1] = str(blocked)
                result = sp.run(command, env=self.environment("ok"), capture_output=True,
                                text=True, timeout=30)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr.strip(),
                    action + " failed: A folder or file blocks the output. Check the project folder and try again.")
                self.assertNotIn('"output"', result.stdout)
                self.assertEqual((self.root/"attempts").read_text().splitlines(), [attempt])
                self.assertTrue(blocked.is_dir())
                self.assertFalse(list(blocked.iterdir()))
                self.assertEqual(self.output.read_bytes(), b"previous output")
                self.assertFalse(list(self.root.glob(".stillframe-*")))

    def test_publish_os_errors_keep_storage_class_and_hide_paths(self):
        expected = {
            errno.EACCES: "Cannot write the output. Check the project folder permissions and try again.",
            errno.EROFS: "Cannot write the output. Check the project folder permissions and try again.",
            errno.EIO: "Cannot save the finished media. Check the project folder and try again.",
        }
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            file = Path(folder)/"staged.mp4"
            file.write_bytes(b"staged")
            for code, message in expected.items():
                error = OSError(code, "publication failed", "private staging path")
                with self.subTest(code=code), patch.object(render.os, "replace", side_effect=error):
                    with self.assertRaises(ValueError) as raised:
                        render.publish_output(file, self.output)
                    self.assertEqual(str(raised.exception), message)
                    self.assertEqual(self.output.read_bytes(), b"previous output")
            for code in (errno.ENOSPC, errno.EDQUOT):
                error = OSError(code, "file system is full", "private staging path")
                with patch.object(render.os, "replace", side_effect=error):
                    with self.assertRaises(OSError) as raised:
                        render.publish_output(file, self.output)
                    self.assertIs(raised.exception, error)

    def test_only_exact_generated_output_path_is_hidden_from_encoder_diagnostics(self):
        for preview, suffix, action, attempts in (
            (False, ".mp4", "Export", ["sequential"]),
            (False, ".gif", "Export", ["sequential"]),
            (True, ".mp4", "Preview", ["seek", "sequential"]),
        ):
            with self.subTest(preview=preview, suffix=suffix):
                command = self.command(preview)
                output = self.output if suffix == ".mp4" else self.root/"saved.gif"
                output.write_bytes(b"previous output")
                command[command.index("--output")+1] = str(output)
                (self.root/"attempts").write_text("")
                result = sp.run(command, env=self.environment("temporary-output-path"),
                                capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr.strip(),
                    action + " failed: FFmpeg failed: Error opening output file [temporary output].\n"
                    "Input diagnostic: " + str(self.source) + "\nOther encoder diagnostic retained")
                self.assertNotIn('"output"', result.stdout)
                self.assertEqual((self.root/"attempts").read_text().splitlines(), attempts)
                self.assertEqual(output.read_bytes(), b"previous output")
                self.assertFalse(list(self.root.glob(".stillframe-*")))

    def test_actual_unavailable_encoder_keeps_cause_without_generated_path(self):
        result = sp.run(self.command(False), env=self.environment("unavailable-encoder"),
                        capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Export failed: FFmpeg failed:", result.stderr)
        self.assertIn("stillframe_test_unavailable_encoder", result.stderr)
        self.assertNotIn(str(self.root/".stillframe-"), result.stderr)
        self.assertNotIn('"output"', result.stdout)
        self.assertEqual((self.root/"attempts").read_text().splitlines(), ["sequential"])
        self.assertEqual(self.output.read_bytes(), b"previous output")

    def test_unrelated_seek_failure_recovers_even_on_exit_228(self):
        self.assertEqual(self.invoke("recover", True), ["seek", "sequential"])
        self.assertEqual(self.output.read_bytes()[4:8], b"ftyp")

    def test_missing_mic_reports_the_requested_operation(self):
        project = self.root/"missing-mic.json"
        project.write_text(json.dumps({**json.loads(self.project.read_text()), "mic": "mic.m4a"}))
        for preview, action in ((True, "Preview"), (False, "Export")):
            with self.subTest(action=action):
                command = self.command(preview)
                command[command.index("--project")+1] = str(project)
                result = sp.run(command, env=self.environment("ok"), capture_output=True,
                                text=True, timeout=15)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr.strip(),
                                 action + " failed: Missing or external project asset: mic.m4a")
                self.assertEqual(result.stdout, "")
                self.assertEqual((self.root/"attempts").read_text(), "")
                self.assertEqual(self.output.read_bytes(), b"previous output")

    def test_cancel_during_stderr_drain(self):
        for preview, action in ((True, b"Preview"), (False, b"Export")):
            with self.subTest(action=action):
                self.check_cancel(preview, action)

    def check_cancel(self, preview, action):
        (self.root/"started").unlink(missing_ok=True)
        with sp.Popen(self.command(preview), env=self.environment("cancel"),
                      stdout=sp.DEVNULL, stderr=sp.PIPE) as proc:
            try:
                deadline = time.monotonic() + 15
                while not (self.root/"started").exists() and time.monotonic() < deadline:
                    time.sleep(.03)
                self.assertTrue((self.root/"started").exists())
                proc.terminate()
                self.assertEqual(proc.wait(timeout=10), 130)
                self.assertEqual(proc.stderr.read().strip(), action + b" cancelled.")
                self.assertEqual(self.output.read_bytes(), b"previous output")
            finally:
                if proc.poll() is None:
                    proc.kill()

    @unittest.skipUnless(sys.platform.startswith("linux") and Path("/dev/full").exists(),
                         "Requires the Linux /dev/full character device")
    def test_real_muxer_full_then_retry_is_byte_identical(self):
        info = os.stat("/dev/full")
        if not stat.S_ISCHR(info.st_mode) or (os.major(info.st_rdev), os.minor(info.st_rdev)) != (1, 7):
            self.skipTest("Not the standard /dev/full device")
        for preview, expected in ((False, "sequential"), (True, "seek")):
            self.assertEqual(self.invoke("ok", preview), [expected])
            previous = self.output.read_bytes()
            self.output.rename(self.root/"previous.mp4")
            self.assertEqual(self.invoke("full", preview), [expected])
            self.assertGreater(int((self.root/"partial").read_text()), 40)
            self.assertFalse(self.output.exists())
            self.assertEqual((self.root/"previous.mp4").read_bytes(), previous)
            self.assertFalse(list(self.root.glob(".stillframe-*")))
            self.assertEqual(self.invoke("ok", preview), [expected])
            self.assertEqual(self.output.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main(verbosity=2)
