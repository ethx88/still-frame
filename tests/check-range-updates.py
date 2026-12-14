"""Count NSH operations for the same unselected Out drag at two clip densities."""
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="sf-range-") as tmp:
    ui = Path(tmp) / "UI"
    shutil.copytree(ROOT / "UI", ui, ignore=shutil.ignore_patterns(".nsh", "node_modules", "connection.ts"))
    shutil.copyfile(ui / "connection.example.ts", ui / "connection.ts")
    shutil.copytree(ROOT / "Core", Path(tmp) / "Core")
    trace = subprocess.check_output(
        ["nsh", "test", "--release", "--trace", "-v", "range-updates.test.tsx"],
        cwd=ui, stderr=subprocess.STDOUT, text=True, timeout=60)

counts = {}
for clips, step, batch in re.findall(r"RANGE-BEGIN (\d+) (-?\d+)(.*?)RANGE-END", trace, re.S):
    counts[int(clips), int(step)] = sum(map(int, re.findall(r"commit: (\d+) ops,", batch)))
for step in (-10, 10):
    small, large = counts[96, step], counts[512, step]
    if not 0 < large <= small:
        raise AssertionError(f"Out step {step}: 96 clips {small} ops, 512 clips {large} ops")
    print(f"PASS: Out step {step}, 96 clips {small} ops, 512 clips {large} ops")
