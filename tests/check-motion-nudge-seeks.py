"""Headless NSH exact Seek trace for the one-second button; not native decoding."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-motion-nudge-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh","node_modules","connection.ts"))
    shutil.copyfile(ui / "connection.example.ts",ui / "connection.ts")
    shutil.copytree(ROOT / "Core",Path(tmp) / "Core")
    result = subprocess.run(["nsh","test","--release","--trace","-v","motion-nudge.test.tsx"],
                            cwd=ui,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
    trace=result.stdout
    if result.returncode:
        raise AssertionError(trace[-8000:])
groups=re.findall(r"MOTION-NUDGE-BEGIN (\[[^\]]+\])(.*?)MOTION-NUDGE-END",trace,re.S)
if len(groups)!=26:
    raise AssertionError(f"Expected 26 single-submit transport traces, got {len(groups)}\n{trace[-4000:]}")
mismatches=[]
for i,(expected,events) in enumerate(groups,1):
    seeks=[float(t) for t in re.findall(r"command: Seek\(([^)]+)\)",events)]
    want=json.loads(expected)
    if seeks!=want:
        mismatches.append((i,want,seeks))
if mismatches:raise AssertionError(f"Incorrect one-second presentation commands: {mismatches}")
print("PASS: 26 single Seek commands: exact Web Motion60, off-grid, clamps, Source, Draft30, and native dispatch fixtures.")
