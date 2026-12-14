"""Check whether NSH dispatch scales with the number of other cue blocks."""
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-cue-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh", "node_modules", "connection.ts"))
    shutil.copyfile(ui / "connection.example.ts", ui / "connection.ts")
    shutil.copytree(ROOT / "Core", Path(tmp) / "Core")
    trace = subprocess.check_output(
        ["nsh", "test", "--release", "--trace", "-v", "caption-updates.test.tsx"],
        cwd=ui, stderr=subprocess.STDOUT, text=True, timeout=60)

counts = {}
for cuts, cues, span, target, batch in re.findall(
        r"CUE-BEGIN (\d+) (\d+) ([\d.]+) (\d+)(.*?)CUE-END", trace, re.S):
    counts[int(cuts), int(cues), float(span), int(target)] = sum(
        map(int, re.findall(r"commit: (\d+) ops,", batch)))
for cuts in (96, 512):
    for target in (3, 2):
        sparse = [counts[cuts, size, 1.5, target] for size in (48, 500, 1000)]
        grouped = counts[cuts, 1000, 2, target]
        if not all(0 < n <= sparse[0] for n in [*sparse, grouped]):
            raise AssertionError(f"{cuts} cuts, cue {target}: sparse {sparse}, grouped {grouped}")
        print(f"PASS: {cuts} cuts, cue {target}: 48/500/1000 gapped {sparse} ops, grouped {grouped} ops")

