"""Separate exact edit-graph A/V continuity from actual lossy delivery."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--baseline",type=Path,default=ROOT)
g=p.add_mutually_exclusive_group()
g.add_argument("--diagnose",action="store_true",help="Preserve the original diagnostic behavior.")
g.add_argument("--legacy-exact-lossy",action="store_true",help="Run original strict decoded lossy frame hash gate.")
args=p.parse_args()
if args.diagnose or args.legacy_exact_lossy:
    cmd=[sys.executable,"-B",str(Path(__file__).with_name("split_audio_legacy.py")),
         "--baseline",str(args.baseline)]
    if args.diagnose:
        cmd.append("--diagnose")
    raise SystemExit(subprocess.call(cmd))
from split_audio_media import run
# This directory contains generated synthetic fixtures, never user media.
# Keep evidence on any failure/cancellation; remove it only after success.
work=Path(tempfile.mkdtemp(prefix="sf-split-causal-"))
try:
    run(work,args.baseline.resolve())
except BaseException:
    try:
        (work/"failure.txt").write_text(traceback.format_exc())
    except OSError:
        pass
    print(f"Retained synthetic split QA evidence: {work}",file=sys.stderr,flush=True)
    raise
else:
    shutil.rmtree(work)
