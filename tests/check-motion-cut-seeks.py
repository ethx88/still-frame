"""Check actual NSH Seek command dispatch for retained-cut navigation.
Headless host fixtures are not native Mac playback or a decoder recording.
Run with the pinned NSH runtime; separately verify decoded pictures on Web.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-motion-cut-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh", "node_modules", "connection.ts"))
    shutil.copyfile(ui / "connection.example.ts", ui / "connection.ts")
    shutil.copytree(ROOT / "Core", Path(tmp) / "Core")
    result = subprocess.run(
        ["nsh", "test", "--release", "--trace", "-v", "motion-cut-navigation.test.tsx"],
        cwd=ui, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    trace = result.stdout
    if result.returncode:
        raise AssertionError(trace[-8000:])

groups = re.findall(r"MOTION-CUT-BEGIN (\[[^\]]+\])(.*?)MOTION-CUT-END", trace, re.S)
if len(groups) != 40:
    raise AssertionError(f"Expected 40 retained-cut and typed Seek traces, got {len(groups)}")
mismatches = []
for i, (expected, events) in enumerate(groups, 1):
    seeks = [float(t) for t in re.findall(r"command: Seek\(([^)]+)\)", events)]
    if seeks != json.loads(expected):
        mismatches.append((i, json.loads(expected), seeks))
if mismatches:
    raise AssertionError(f"Incorrect presentation commands: {mismatches}")
print("PASS: 40 single Seek commands across Web Motion60, off-grid, Source, Draft30 and native dispatch fixtures.")
