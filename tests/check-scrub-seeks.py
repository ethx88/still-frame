"""Check actual NSH video commands for the mixed-rate scrub regression, no live bridge."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-scrub-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh", "node_modules", "connection.ts"))
    shutil.copyfile(ui / "connection.example.ts", ui / "connection.ts")
    shutil.copytree(ROOT / "Core", Path(tmp) / "Core")
    trace = subprocess.check_output(
        ["nsh", "test", "--release", "--trace", "-v", "--filter", "scrub release commands", "scrub.test.tsx"],
        cwd=ui, stderr=subprocess.STDOUT, text=True, timeout=60)

cases = re.findall(r"SCRUB-BEGIN (\[[^\]]+\])(.*?)SCRUB-END", trace, re.S)
if len(cases) != 14:
    raise AssertionError(f"Expected 14 scrub traces, got {len(cases)}")
for i, (expected, events) in enumerate(cases, 1):
    seeks = [float(t) for t in re.findall(r"command: Seek\(([^)]+)\)", events)]
    if seeks != json.loads(expected):
        raise AssertionError(f"Scrub {i}: expected {expected}, got {seeks}")
print("PASS: 14 NSH slider gestures, including exact Source/Draft release and media swaps.")

holds = re.findall(r"HOLD-BEGIN (\[[^\]]*\])(.*?)HOLD-UP (\[[^\]]*\])(.*?)HOLD-END", trace, re.S)
if len(holds) != 14:
    raise AssertionError(f"Expected 14 held scrub traces, got {len(holds)}")
for i, (held, before, released, after) in enumerate(holds, 1):
    for phase, expected, events in [("held",held,before), ("released",released,after)]:
        seeks = [float(t) for t in re.findall(r"command: Seek\(([^)]+)\)", events)]
        if seeks != json.loads(expected):
            raise AssertionError(f"Gesture {i} {phase}: expected {expected}, got {seeks}")
print("PASS: 14 coalesced gestures with exact commands before and after release or cancellation.")
