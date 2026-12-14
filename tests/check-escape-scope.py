"""Trace the actual window shortcut table. NSH tests intercept all capture calls."""
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-escape-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh", "node_modules", "connection.ts"))
    shutil.copyfile(ui / "connection.example.ts", ui / "connection.ts")
    shutil.copytree(ROOT / "Core", Path(tmp) / "Core")
    trace = subprocess.check_output(
        ["nsh", "test", "--release", "--trace", "-v", "--filter", "Window Escape scope", "main.test.tsx"],
        cwd=ui, stderr=subprocess.STDOUT, text=True, timeout=60)

for platform in ("macos", "linux"):
    step = re.search(rf"ESC-READY {platform}(.*?)ESC-END {platform}", trace, re.S)
    if not step:
        raise AssertionError(f"Missing {platform} trace")
    tables = re.findall(r"Keymap\(Keymap [^\n]+", step[1])
    counts = [line.count("key: Escape ") for line in tables]
    # Two Escape cancellations, a button cancellation and a completed delay.
    if counts != [1, 0] * 4:
        raise AssertionError(f"{platform} Escape registrations: {counts}")
    print(f"PASS {platform} fixture: each countdown adds one Escape shortcut and removes it once")

